"""039 contract boundary; 050 installs the real executor. Never enqueue a stub."""

from fastapi import APIRouter, Request

from src.apis.durable import authorize, failure
from src.contracts.business_transport import Capability, Status, Submission
from src.contracts.durable import DurableFailure

router = APIRouter(tags=["durable business workflow"])


@router.get(
    "/internal/v1/business-capability",
    response_model=Capability,
    responses={401: {"model": DurableFailure}, 503: {"model": DurableFailure}},
)
async def capability(request: Request):
    denied = await authorize(request)
    return denied if denied is not None else Capability()


@router.post(
    "/internal/v1/business-runs",
    response_model=Status,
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
    return (
        denied
        if denied is not None
        else failure(request, "business_pipeline_unavailable", 503)
    )


@router.get(
    "/internal/v1/business-runs/{request_id}",
    response_model=Status,
    responses={401: {"model": DurableFailure}, 503: {"model": DurableFailure}},
)
async def status(request_id: str, request: Request):
    denied = await authorize(request)
    return (
        denied
        if denied is not None
        else failure(request, "business_pipeline_unavailable", 503)
    )
