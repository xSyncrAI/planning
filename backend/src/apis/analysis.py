"""Owner-only immutable submission commands and scoped recovery metadata."""

import asyncio
import json

from pydantic import ValidationError
from starlette.responses import JSONResponse

from src import analysis_requests as service
from src import batch_progress
from src.analysis_models import (
    AnalysisErrorEnvelope,
    Command,
    ExecutionCounts,
    ExecutionPage,
    Readiness,
    Receipt,
    RequestMetadata,
    RequestPage,
)
from src.apis.accounts import single
from src.apis.cases import response
from src.apis.intake_provenance import contract
from src.authorization import AccessDenied, OwnerRouter
from src.case_corrections import owner
from src.case_inspection import identifier
from src.contracts.progress import (
    BatchProgress,
    BatchProgressV2,
    ProgressPage,
    RequestProgressPage,
    RunOutcomes,
)
from src.correction_models import unique_object

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}", tags=["Analysis requests"]
)
ERRORS = {
    s: {"model": AnalysisErrorEnvelope}
    for s in (401, 403, 404, 408, 409, 413, 415, 422, 503)
}


def metadata(resource, *extra, collection=False):
    value = contract(resource)
    if not collection:
        value["parameters"] = [p for p in value["parameters"] if p["in"] == "path"]
    for name in extra:
        value["parameters"].append(
            dict(
                name=name,
                **{"in": "path"},
                required=True,
                schema=dict(type="string", format="uuid"),
            )
        )
    return value


@router.operation(
    "/batches/{batch_id}/analysis-readiness",
    permission="read",
    methods=["GET"],
    read_snapshot=True,
    response_model=Readiness,
    responses=ERRORS,
    openapi_extra=metadata("batch_id"),
)
def readiness(request, c, p):
    return response(
        Readiness,
        service.readiness(
            c,
            p,
            identifier(request.path_params["batch_id"]),
            settings=request.app.state.settings,
        ),
    )


@router.operation(
    "/cases/{case_id}/analysis-readiness",
    permission="read",
    methods=["GET"],
    read_snapshot=True,
    response_model=Readiness,
    responses=ERRORS,
    openapi_extra=metadata("case_id"),
)
def rerun_readiness(request, c, p):
    return response(
        Readiness,
        service.readiness(
            c,
            p,
            None,
            identifier(request.path_params["case_id"]),
            settings=request.app.state.settings,
        ),
    )


@router.operation(
    "/batches/{batch_id}/analysis-submissions/{submission_id}",
    permission="read",
    methods=["GET"],
    response_model=Receipt,
    responses=ERRORS,
    openapi_extra=metadata("batch_id", "submission_id"),
)
def receipt(request, c, p):
    return response(
        Receipt,
        service.receipt(
            c,
            p,
            identifier(request.path_params["batch_id"]),
            identifier(request.path_params["submission_id"]),
        ),
    )


@router.operation(
    "/batches/{batch_id}/analysis-submissions/{submission_id}/requests",
    permission="read",
    methods=["GET"],
    response_model=RequestPage,
    responses=ERRORS,
    openapi_extra=metadata("batch_id", "submission_id", collection=True),
)
def requests(request, c, p):
    return response(
        RequestPage,
        service.requests(
            request,
            c,
            p,
            identifier(request.path_params["batch_id"]),
            identifier(request.path_params["submission_id"]),
        ),
    )


@router.operation(
    "/batches/{batch_id}/analysis-submissions/{submission_id}/requests/{request_id}",
    permission="read",
    methods=["GET"],
    response_model=RequestMetadata,
    responses=ERRORS,
    openapi_extra=metadata("batch_id", "submission_id", "request_id"),
)
def request_metadata(request, c, p):
    return response(
        RequestMetadata,
        service.request_metadata(
            c,
            p,
            identifier(request.path_params["batch_id"]),
            identifier(request.path_params["submission_id"]),
            identifier(request.path_params["request_id"]),
        ),
    )


def preflight(request, c, p):
    owner(p)
    service.locate(
        c,
        p,
        identifier(request.path_params["batch_id"])
        if "batch_id" in request.path_params
        else None,
        identifier(request.path_params["case_id"])
        if "case_id" in request.path_params
        else None,
    )


async def transfer(request, run, _):
    if single(request, "content-type") != "application/json":
        raise AccessDenied(415, "unsupported_media_type")
    key = single(request, "idempotency-key")
    if (
        not key
        or not 1 <= len(key) <= 256
        or any(ord(x) < 33 or ord(x) > 126 for x in key)
    ):
        raise AccessDenied(422, "validation_error")
    data = bytearray()
    try:
        async with asyncio.timeout(10):
            async for chunk in request.stream():
                if len(data) + len(chunk) > 32768:
                    raise AccessDenied(413, "invalid_request")
                data.extend(chunk)
        try:
            value = json.loads(bytes(data), object_pairs_hook=unique_object)
            command = Command.model_validate_json(
                json.dumps(value, allow_nan=False), strict=True
            )
        except (ValueError, ValidationError, RecursionError, UnicodeError):
            raise AccessDenied(422, "validation_error") from None
        batch = (
            identifier(request.path_params["batch_id"])
            if "batch_id" in request.path_params
            else None
        )
        case = (
            identifier(request.path_params["case_id"])
            if "case_id" in request.path_params
            else None
        )
        receipt = await run(
            lambda c, p: service.submit(
                c, p, batch, case, key, command, request.app.state.settings
            )
        )
        return JSONResponse(
            Receipt.model_validate(receipt).model_dump(mode="json"), status_code=202
        )
    except TimeoutError:
        raise AccessDenied(408, "transfer_timeout") from None


def command_schema():
    schema = Command.model_json_schema()
    return schema


EXAMPLE_COMMAND = dict(
    business_pack_id="procure_to_pay",
    pack_version="fixture-v0.1",
    rule_set_id="00000000-0000-4000-8000-000000000001",
    schema_version="application-analysis-v1",
    evaluator_version="fixture-v0.1-zero-v1",
    definition_fingerprint="a" * 64,
    expected_context_generation="1",
)
EXAMPLE_RECEIPT = dict(
    id="00000000-0000-4000-8000-000000000002",
    batch_id="00000000-0000-4000-8000-000000000003",
    case_id=None,
    context_generation="1",
    created_at="2026-11-19T00:00:00Z",
    request_count=1,
    requests_url="/api/v1/organizations/00000000-0000-4000-8000-000000000004/batches/00000000-0000-4000-8000-000000000003/analysis-submissions/00000000-0000-4000-8000-000000000002/requests",
)
for status, code in (
    (401, "unauthenticated"),
    (403, "forbidden"),
    (404, "not_found"),
    (408, "transfer_timeout"),
    (409, "version_conflict"),
    (413, "invalid_request"),
    (415, "unsupported_media_type"),
    (422, "validation_error"),
    (503, "dependency_unavailable"),
):
    ERRORS[status]["content"] = {
        "application/json": {
            "examples": {
                code: {
                    "value": {
                        "error": {
                            "code": code,
                            "correlation_id": "00000000-0000-4000-8000-000000000005",
                            "details": [],
                        }
                    }
                }
            }
        }
    }


for path, resource in (
    ("/batches/{batch_id}/analysis", "batch_id"),
    ("/cases/{case_id}/analysis", "case_id"),
):
    extra = metadata(resource)
    extra["parameters"].extend(
        [
            dict(
                name=name,
                **{"in": "header"},
                required=True,
                schema=dict(
                    type="string", maxLength=256 if name == "Idempotency-Key" else 4096
                ),
            )
            for name in ("Origin", "X-CSRF-Token", "Idempotency-Key")
        ]
    )
    extra["requestBody"] = {
        "required": True,
        "content": {
            "application/json": {
                "schema": command_schema(),
                "examples": {
                    "pinned_configuration": {
                        "value": dict(
                            EXAMPLE_COMMAND,
                            **(
                                {"expected_case_version": "1"}
                                if resource == "case_id"
                                else {}
                            ),
                        )
                    }
                },
            }
        },
    }
    router.streaming(
        path,
        prepare=preflight,
        transfer=transfer,
        status_code=202,
        responses={
            202: {
                "model": Receipt,
                "content": {
                    "application/json": {
                        "examples": {"queued": {"value": EXAMPLE_RECEIPT}}
                    }
                },
            },
            **ERRORS,
        },
        openapi_extra=extra,
    )


@router.operation(
    "/batches/{batch_id}/analysis-submissions/{submission_id}/execution",
    permission="read",
    methods=["GET"],
    read_snapshot=True,
    response_model=ExecutionCounts,
    responses=ERRORS,
    openapi_extra=metadata("batch_id", "submission_id"),
)
def execution(request, c, p):
    return response(
        ExecutionCounts,
        service.execution(
            c,
            p,
            identifier(request.path_params["batch_id"]),
            identifier(request.path_params["submission_id"]),
        ),
    )


@router.operation(
    "/batches/{batch_id}/analysis-submissions/{submission_id}/execution/requests",
    permission="read",
    methods=["GET"],
    read_snapshot=True,
    response_model=ExecutionPage,
    responses=ERRORS,
    openapi_extra=metadata("batch_id", "submission_id", collection=True),
)
def execution_requests(request, c, p):
    return response(
        ExecutionPage,
        service.execution_requests(
            request,
            c,
            p,
            identifier(request.path_params["batch_id"]),
            identifier(request.path_params["submission_id"]),
        ),
    )


@router.operation(
    "/batches/{batch_id}/analysis-submissions/{submission_id}/progress",
    permission="read",
    methods=["GET"],
    read_snapshot=True,
    response_model=BatchProgress,
    responses=ERRORS,
    openapi_extra=metadata("batch_id", "submission_id"),
)
def progress(request, c, p):
    return response(
        BatchProgress,
        batch_progress.progress(
            c,
            p,
            identifier(request.path_params["batch_id"]),
            identifier(request.path_params["submission_id"]),
        ),
    )


@router.operation(
    "/batches/{batch_id}/analysis-submissions/{submission_id}/progress/requests",
    permission="read",
    methods=["GET"],
    read_snapshot=True,
    response_model=RequestProgressPage,
    responses=ERRORS,
    openapi_extra=metadata("batch_id", "submission_id", collection=True),
)
def request_progress(request, c, p):
    return response(
        RequestProgressPage,
        batch_progress.request_progress(
            request,
            c,
            p,
            identifier(request.path_params["batch_id"]),
            identifier(request.path_params["submission_id"]),
        ),
    )


@router.operation(
    "/analysis-progress",
    permission="read",
    methods=["GET"],
    read_snapshot=True,
    response_model=ProgressPage,
    responses=ERRORS,
    openapi_extra={
        "security": [{"OwnerCookie": []}],
        "parameters": [
            {
                "name": "organization_id",
                "in": "path",
                "required": True,
                "schema": {"type": "string", "format": "uuid"},
            },
            {
                "name": "limit",
                "in": "query",
                "schema": {
                    "type": "integer",
                    "minimum": 1,
                    "maximum": 20,
                    "default": 20,
                },
            },
            {
                "name": "cursor",
                "in": "query",
                "schema": {"type": "string", "maxLength": 4096},
            },
        ],
    },
)
def progress_discovery(request, c, p):
    return response(ProgressPage, batch_progress.discover(request, c, p))


@router.operation(
    "/batches/{batch_id}/analysis-submissions/{submission_id}/progress/v2",
    permission="read",
    methods=["GET"],
    read_snapshot=True,
    response_model=BatchProgressV2,
    responses=ERRORS,
    openapi_extra=metadata("batch_id", "submission_id"),
)
def progress_v2(request, c, p):
    return response(
        BatchProgressV2,
        batch_progress.progress(
            c,
            p,
            identifier(request.path_params["batch_id"]),
            identifier(request.path_params["submission_id"]),
            version=2,
        ),
    )


@router.operation(
    "/batches/{batch_id}/analysis-submissions/{submission_id}/progress/outcomes",
    permission="read",
    methods=["GET"],
    read_snapshot=True,
    response_model=RunOutcomes,
    responses=ERRORS,
    openapi_extra=metadata("batch_id", "submission_id"),
)
def progress_outcomes(request, c, p):
    return response(
        RunOutcomes,
        batch_progress.outcomes(
            c,
            p,
            identifier(request.path_params["batch_id"]),
            identifier(request.path_params["submission_id"]),
        ),
    )
