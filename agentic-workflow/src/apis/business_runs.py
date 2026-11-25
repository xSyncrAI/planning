"""Authenticated real business execution; retained v1 never becomes a skeleton."""

from uuid import UUID

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from src.apis.durable import authorize, failure
from src.contracts.business_transport import (
    MAX_INPUT,
    Capability,
    Status,
    Submission,
    canonical,
)
from src.contracts.business_v2 import (
    BusinessCapabilityV2,
    BusinessStatusV2,
    BusinessSubmissionV2,
)
from src.contracts.business_v3 import (
    BusinessCapabilityV3,
    BusinessStatusV3,
    BusinessSubmissionV3,
)
from src.contracts.business_v4 import (
    BusinessCapabilityV4,
    BusinessStatusV4,
    BusinessSubmissionV4,
)
from src.contracts.durable import DurableFailure
from src.contracts.progress import Observation
from src.durable_store import Conflict

router = APIRouter(tags=["durable business workflow"])


@router.get(
    "/internal/v1/business-capability",
    response_model=Capability
    | BusinessCapabilityV2
    | BusinessCapabilityV3
    | BusinessCapabilityV4,
    responses={401: {"model": DurableFailure}, 503: {"model": DurableFailure}},
)
async def capability(request: Request):
    denied = await authorize(request)
    if denied is not None:
        return denied
    available = await business_ready(request)
    if (
        available
        and request.app.state.settings.extraction_enabled
        and await run_in_threadpool(request.app.state.durable_store.extraction_ready)
    ):
        return BusinessCapabilityV4(available=True, reason=None)
    if available and await run_in_threadpool(
        request.app.state.durable_store.matching_ready
    ):
        return BusinessCapabilityV3(available=True, reason=None)
    return BusinessCapabilityV2(
        available=available,
        reason=None if available else "business_pipeline_unavailable",
    )


async def business_ready(request):
    if not request.app.state.settings.business_enabled:
        return False
    try:
        return await run_in_threadpool(request.app.state.durable_store.business_ready)
    except Exception:
        return False


@router.post(
    "/internal/v1/business-runs",
    response_model=Status | BusinessStatusV2 | BusinessStatusV3 | BusinessStatusV4,
    status_code=202,
    responses={401: {"model": DurableFailure}, 503: {"model": DurableFailure}},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": Submission.model_json_schema(
                        ref_template="#/components/schemas/{model}"
                    )
                }
            },
        }
    },
)
async def submit(request: Request):
    denied = await authorize(request)
    if denied is not None:
        return denied
    if not await business_ready(request):
        return failure(request, "business_pipeline_unavailable", 503)
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_INPUT:
            return failure(request, "request_too_large", 413)
        body.extend(chunk)
    try:
        # Pydantic JSON parsing rejects unsupported v1/foreign mapping versions.
        import json

        kind = json.loads(body).get("transport_version")
        model = (
            BusinessSubmissionV4
            if kind == "durable-business-v4"
            else BusinessSubmissionV3
            if kind == "durable-business-v3"
            else BusinessSubmissionV2
        )
        payload = model.model_validate_json(body)
        if kind == "durable-business-v4" and (
            not request.app.state.settings.extraction_enabled
            or not await run_in_threadpool(
                request.app.state.durable_store.extraction_ready
            )
        ):
            return failure(request, "pdf_extraction_unavailable", 503)
        if kind == "durable-business-v3" and not await run_in_threadpool(
            request.app.state.durable_store.matching_ready
        ):
            return failure(request, "business_pipeline_unavailable", 503)
        if len(canonical(payload).encode()) > MAX_INPUT:
            return failure(request, "request_too_large", 413)
    except (ValueError, TypeError):
        return failure(request, "invalid_business_request", 422)
    try:
        return await run_in_threadpool(
            request.app.state.durable_store.business_enqueue, payload
        )
    except Conflict:
        return failure(request, "workflow_payload_conflict", 409)
    except Exception:
        return failure(request, "business_pipeline_unavailable", 503)


@router.get(
    "/internal/v1/business-runs/{request_id}",
    response_model=Status | BusinessStatusV2 | BusinessStatusV3 | BusinessStatusV4,
    responses={401: {"model": DurableFailure}, 503: {"model": DurableFailure}},
)
async def status(request_id: str, request: Request):
    denied = await authorize(request)
    if denied is not None:
        return denied
    if not request.app.state.settings.business_enabled:
        return failure(request, "business_pipeline_unavailable", 503)
    try:
        if str(UUID(request_id)) != request_id:
            return failure(request, "invalid_request_id", 422)
        result = await run_in_threadpool(
            request.app.state.durable_store.business_status, request_id
        )
        return result if result is not None else failure(request, "run_not_found", 404)
    except Exception:
        return failure(request, "business_pipeline_unavailable", 503)


@router.get(
    "/internal/v1/business-runs/{request_id}/progress",
    response_model=Observation,
    responses={401: {"model": DurableFailure}, 503: {"model": DurableFailure}},
)
async def progress(request_id: str, request: Request):
    denied = await authorize(request)
    if denied is not None:
        return denied
    try:
        if str(UUID(request_id)) != request_id:
            return failure(request, "invalid_request_id", 422)
        result = await run_in_threadpool(
            request.app.state.durable_store.stage_status, request_id
        )
        return (
            result
            if result is not None
            else failure(request, "progress_unavailable", 404)
        )
    except Exception:
        return failure(request, "progress_unavailable", 503)
