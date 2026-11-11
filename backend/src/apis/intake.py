"""Owner batches and bounded private staging; no parsing or preview routes."""

import asyncio
import time
from datetime import datetime, timezone
from typing import Literal
from uuid import UUID

from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator
from starlette.concurrency import run_in_threadpool
from starlette.requests import ClientDisconnect
from starlette.responses import JSONResponse

from src import intake
from src.apis.accounts import single
from src.authorization import AccessDenied, OwnerRouter
from src.contracts.foundation import ErrorCode, FieldError, IntakeOccurrence
from src.intake_multipart import Multipart
from src.intake_storage import AttemptFiles

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}/batches", tags=["Owner intake"]
)


class IntakeError(BaseModel):
    code: (
        ErrorCode
        | Literal[
            "intake_in_progress",
            "intake_failed",
            "intake_limit",
            "intake_capacity",
            "invalid_intake",
            "unsupported_media_type",
            "transfer_timeout",
            "transfer_interrupted",
        ]
    )
    correlation_id: UUID
    details: list[FieldError]


class IntakeErrorEnvelope(BaseModel):
    error: IntakeError


ERRORS = {
    s: {"model": IntakeErrorEnvelope}
    for s in (401, 403, 404, 408, 409, 413, 415, 422, 503)
}


class BatchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(strict=True, min_length=1, max_length=4096)

    @field_validator("name")
    @classmethod
    def valid_name(cls, value):
        if not value.strip() or "\x00" in value:
            raise ValueError("Invalid batch name")
        return value.strip()


class Batch(BaseModel):
    id: UUID
    organization_id: UUID
    name: str
    state: Literal["staging", "ready", "analyzing", "failed"]


class ValidationState(BaseModel):
    state: Literal["pending", "running", "retry_wait", "succeeded", "failed"]
    reason: str | None = None
    detected_profile: Literal["pdf", "csv", "txt", "eml"] | None = None
    policy_version: str | None = None


class DocumentState(BaseModel):
    id: UUID
    ordinal: int
    validation: ValidationState | None = None
    normalization: "NormalizationState | None" = None
    filename: str
    media_type: str | None
    content_hash: str | None
    byte_count: int
    state: Literal["staged", "quarantined", "validated", "failed", "finalized"]
    failure_code: str | None


class NormalizationState(BaseModel):
    state: Literal[
        "pending", "running", "retry_wait", "succeeded", "failed", "deferred"
    ]
    adapter_version: str
    schema_version: str
    reason: (
        Literal[
            "invalid_mapping",
            "unsupported_layout",
            "extraction_deferred",
            "normalization_resource_limit",
            "storage_integrity",
            "dependency_unavailable",
        ]
        | None
    ) = None
    record_count: int | None = None
    finding_count: int | None = None


class TransferState(BaseModel):
    id: UUID
    kind: Literal["initial", "replay"]
    state: Literal["receiving", "admitted", "failed", "complete"]
    failure_code: str | None
    cleanup_state: Literal["pending", "retained", "removed", "failed"]
    deadline: datetime


class OperationState(BaseModel):
    id: UUID
    state: Literal["receiving", "admitted", "failed"]
    occurrence_id: UUID | None
    failure_code: str | None
    attempts: list[TransferState]
    documents: list[DocumentState]


class BatchInspection(Batch):
    intakes: list[OperationState]


def response(value, status=200):
    return JSONResponse(
        jsonable_encoder(value),
        status_code=status,
        headers={"Cache-Control": "no-store"},
    )


async def bounded_json(request):
    data = bytearray()
    async with asyncio.timeout(10):
        async for chunk in request.stream():
            if len(data) + len(chunk) > 32768:
                raise AccessDenied(413, "intake_limit")
            data.extend(chunk)
    try:
        return BatchInput.model_validate_json(data)
    except (ValidationError, ValueError):
        raise AccessDenied(422, "invalid_intake") from None


def preflight_create(request, c, p):
    return None


async def create_transfer(request, run, _):
    try:
        if single(request, "content-type") != "application/json":
            raise AccessDenied(415, "unsupported_media_type")
        data = await bounded_json(request)
        return response(await run(lambda c, p: intake.create(c, p, data.name)), 201)
    except TimeoutError:
        raise AccessDenied(408, "transfer_timeout") from None


router.streaming(
    "",
    prepare=preflight_create,
    transfer=create_transfer,
    responses={201: {"model": Batch}, **ERRORS},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": BatchInput.model_json_schema()}},
        }
    },
)


@router.operation(
    "/{batch_id}",
    permission="read",
    methods=["GET"],
    responses={200: {"model": BatchInspection}, **ERRORS},
)
def inspect_batch(request, c, p):
    # Expiry is surfaced as receiving until maintenance/write recovery terminalizes it.
    result = intake.inspect(c, p, request.path_params["batch_id"])
    validator = getattr(request.app.state, "validator", None)
    status = getattr(validator, "status", None)
    if status in ("scanner_unavailable", "dependency_unavailable"):
        for operation in result["intakes"]:
            for document in operation["documents"]:
                validation = document.get("validation")
                if validation and validation["state"] == "pending":
                    # This is live dependency feedback, not a fabricated attempt
                    # or terminal per-file finding. Persisted outcomes stay intact.
                    validation["reason"] = status
    return result


def prepare_upload(request, c, p):
    key = single(request, "idempotency-key")
    if not key or len(key) > 256 or "\x00" in key:
        raise AccessDenied(422, "invalid_intake")
    content = single(request, "content-type")
    Multipart(content, None)  # Validate framing header before reservation.
    if not request.app.state.settings.intake_quarantine_root:
        raise AccessDenied(503, "dependency_unavailable")
    return intake.reserve(c, p, request.path_params["batch_id"], key)


async def transfer(request, run, reservation):
    if "error" in reservation:
        raise AccessDenied(409, reservation["error"])
    storage = None
    deadline = time.monotonic() + max(
        0, (reservation["deadline"] - datetime.now(timezone.utc)).total_seconds()
    )
    failure = "transfer_failed"
    try:
        async with asyncio.timeout_at(deadline):
            storage = await run_in_threadpool(
                AttemptFiles,
                request.app.state.settings.intake_quarantine_root,
                reservation["id"],
                request.app.state.settings.intake_storage_slots,
            )
            parser = Multipart(single(request, "content-type"), storage)
            async for chunk in request.stream():
                await run_in_threadpool(parser.feed, chunk)
            await run_in_threadpool(parser.finish)
            result = await run(
                lambda c, p: intake.admit(
                    c, p, reservation, storage.files, request.state.correlation_id
                )
            )
            if "error" in result:
                raise AccessDenied(409, result["error"])
            return response(result, 200 if reservation["kind"] == "replay" else 201)
    except TimeoutError:
        failure = "transfer_timeout"
        raise AccessDenied(408, failure) from None
    except ClientDisconnect:
        failure = "transfer_interrupted"
        raise AccessDenied(408, failure) from None
    except AccessDenied as exc:
        failure = exc.code
        raise
    finally:
        if storage is not None:
            await run_in_threadpool(storage.close)
        # Admission is immutable; this only terminalizes still-receiving attempts.
        # If authority/storage is gone, expiry + explicit cleanup recovers it.
        try:
            await run(lambda c, p: intake.fail(c, p, reservation, failure))
        except (AccessDenied, ValueError, OSError):
            pass


router.streaming(
    "/{batch_id}/documents",
    prepare=prepare_upload,
    transfer=transfer,
    responses={
        200: {"model": IntakeOccurrence},
        201: {"model": IntakeOccurrence},
        **ERRORS,
    },
    openapi_extra={
        "parameters": [
            {
                "in": "header",
                "name": "Idempotency-Key",
                "required": True,
                "schema": {"type": "string", "minLength": 1, "maxLength": 256},
            }
        ],
        "requestBody": {
            "required": True,
            "content": {
                "multipart/form-data": {
                    "schema": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["files"],
                        "properties": {
                            "files": {
                                "type": "array",
                                "minItems": 1,
                                "maxItems": 10,
                                "items": {"type": "string", "format": "binary"},
                            }
                        },
                    }
                }
            },
        },
    },
)
