"""Authenticated opt-in durable skeleton transport, separate from diagnostics."""

import hmac
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from fastapi.security import HTTPBearer
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from src.contracts.durable import (
    MAX_INPUT,
    Acceptance,
    DurableFailure,
    RunStatus,
    RunSubmission,
)
from src.durable_store import Conflict

router = APIRouter(tags=["durable workflow"])
bearer = HTTPBearer(auto_error=False)
ERRORS = {code: {"model": DurableFailure} for code in (401, 404, 409, 413, 422, 503)}


def failure(request, code, status):
    return JSONResponse(
        status_code=status,
        content={
            "error": {"code": code, "correlation_id": request.state.correlation_id}
        },
    )


async def authorize(request):
    if not request.app.state.settings.durable_enabled:
        return failure(request, "durable_unavailable", 503)
    credential = await bearer(request)
    secret = request.app.state.durable_secret.get_secret_value()
    if credential is None or not hmac.compare_digest(
        credential.credentials.encode(), secret.encode()
    ):
        return failure(request, "service_unauthorized", 401)
    return None


@router.post(
    "/internal/v1/runs",
    status_code=202,
    response_model=Acceptance,
    responses=ERRORS,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {
                    "schema": RunSubmission.model_json_schema(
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
    body = bytearray()
    async for chunk in request.stream():
        if len(body) + len(chunk) > MAX_INPUT:
            return failure(request, "request_too_large", 413)
        body.extend(chunk)
    try:
        payload = RunSubmission.model_validate_json(body)
        if len(payload.canonical().encode()) > MAX_INPUT:
            return failure(request, "request_too_large", 413)
    except (ValidationError, ValueError, UnicodeError):
        return failure(request, "invalid_run_request", 422)
    try:
        return await run_in_threadpool(request.app.state.durable_store.enqueue, payload)
    except Conflict:
        return failure(request, "idempotency_conflict", 409)
    except Exception:
        return failure(request, "durable_unavailable", 503)


@router.get(
    "/internal/v1/runs/{request_id}", response_model=RunStatus, responses=ERRORS
)
async def status(request_id: str, request: Request):
    denied = await authorize(request)
    if denied is not None:
        return denied
    try:
        if str(UUID(request_id)) != request_id:
            raise ValueError
    except ValueError:
        return failure(request, "invalid_request_id", 422)
    try:
        result = await run_in_threadpool(
            request.app.state.durable_store.status, request_id
        )
        if result is None:
            return failure(request, "run_not_found", 404)
        return result
    except Exception:
        return failure(request, "durable_unavailable", 503)


@router.get("/health/ready")
async def ready(request: Request):
    if not request.app.state.settings.durable_enabled:
        return JSONResponse(
            status_code=503,
            content={"status": "unavailable", "capability": "durable_disabled"},
        )
    try:
        ok = await run_in_threadpool(request.app.state.durable_store.ready)
    except Exception:
        ok = False
    return JSONResponse(
        status_code=200 if ok else 503,
        content={
            "status": "ready" if ok else "unavailable",
            "capability": "durable_database_schema_worker",
        },
    )
