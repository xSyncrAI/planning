"""Owner-only decision commands, bounded receipts and advisory context."""

import asyncio
import json
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field

from src import case_decisions as service
from src.apis.accounts import single
from src.apis.case_corrections import command_contract
from src.apis.cases import response
from src.apis.intake_provenance import contract
from src.authorization import AccessDenied, OwnerRouter
from src.case_corrections import owner
from src.case_inspection import get_case, identifier
from src.decision_models import (
    BODY_LIMIT,
    DecisionCommand,
    DecisionContext,
    DecisionPage,
    DecisionReceipt,
    LegacyDecision,
    parse_command,
)

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}/cases", tags=["Case decisions"]
)


class DecisionError(BaseModel):
    code: Literal[
        "unauthenticated",
        "forbidden",
        "not_found",
        "version_conflict",
        "idempotency_conflict",
        "stale_analysis",
        "invalid_decision_scope",
        "decision_blocked",
        "case_not_editable",
        "validation_error",
        "invalid_case_query",
        "invalid_request",
        "transfer_timeout",
        "unsupported_media_type",
        "dependency_unavailable",
    ]
    correlation_id: UUID
    details: list[dict] = Field(max_length=0)


class DecisionErrorEnvelope(BaseModel):
    error: DecisionError


ERRORS = {
    s: {"model": DecisionErrorEnvelope}
    for s in (401, 403, 404, 408, 409, 413, 415, 422, 503)
}


def preflight(request, c, p):
    owner(p)
    get_case(c, p, identifier(request.path_params["case_id"]))


async def transfer(request, run, _):
    if single(request, "content-type") != "application/json":
        raise AccessDenied(415, "unsupported_media_type")
    body = bytearray()
    try:
        async with asyncio.timeout(10):
            async for chunk in request.stream():
                if len(body) + len(chunk) > BODY_LIMIT:
                    raise AccessDenied(413, "invalid_request")
                body.extend(chunk)
        try:
            command = parse_command(bytes(body))
        except (ValueError, RecursionError, UnicodeError):
            raise AccessDenied(422, "validation_error") from None
        value = await run(
            lambda c, p: service.apply(
                c, p, identifier(request.path_params["case_id"]), command
            )
        )
        receipt = DecisionReceipt.model_validate_json(json.dumps(value))
        return response(DecisionReceipt, receipt)
    except TimeoutError:
        raise AccessDenied(408, "transfer_timeout") from None


def schema(model):
    value = model.model_json_schema()
    definitions = value.pop("$defs", {})

    def expand(v):
        if isinstance(v, dict):
            if "$ref" in v:
                return expand(definitions[v["$ref"].split("/")[-1]])
            return {k: expand(x) for k, x in v.items()}
        return [expand(x) for x in v] if isinstance(v, list) else v

    return expand(value)


router.streaming(
    "/{case_id}/decisions",
    prepare=preflight,
    transfer=transfer,
    responses={200: {"model": DecisionReceipt}, **ERRORS},
    openapi_extra={
        **command_contract(),
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": schema(DecisionCommand)}},
        },
    },
)


def options(model, detail=False):
    extra = contract("case_id")
    for parameter in extra["parameters"]:
        if parameter["name"] == "limit":
            parameter["schema"]["default"] = 25
    if detail:
        extra["parameters"] = [p for p in extra["parameters"] if p["in"] == "path"]
        extra["parameters"].append(
            dict(
                name="decision_id",
                **{"in": "path"},
                required=True,
                schema={"type": "string", "format": "uuid"},
            )
        )
    return dict(
        permission="read",
        methods=["GET"],
        read_snapshot=True,
        response_model=model,
        responses=ERRORS,
        openapi_extra=extra,
    )


@router.operation("/{case_id}/decision-context", **options(DecisionContext))
def decision_context(request, c, p):
    return response(
        DecisionContext,
        DecisionContext.model_validate_json(
            json.dumps(
                service.context(
                    request, c, p, identifier(request.path_params["case_id"])
                )
            )
        ),
    )


@router.operation("/{case_id}/decisions", **options(DecisionPage))
def decision_list(request, c, p):
    value = service.receipts(request, c, p, identifier(request.path_params["case_id"]))
    return response(DecisionPage, DecisionPage.model_validate_json(json.dumps(value)))


@router.operation(
    "/{case_id}/decisions/{decision_id}",
    **options(DecisionReceipt | LegacyDecision, True),
)
def decision_detail(request, c, p):
    value = service.receipts(
        request,
        c,
        p,
        identifier(request.path_params["case_id"]),
        identifier(request.path_params["decision_id"]),
    )
    model = (
        LegacyDecision if value.get("receipt_available") is False else DecisionReceipt
    )
    return response(model, model.model_validate_json(json.dumps(value)))
