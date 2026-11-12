"""Scoped intake history and field provenance inspection."""

from typing import Any, Literal

from pydantic import BaseModel

from src.apis.intake import IntakeErrorEnvelope
from src.authorization import OwnerRouter
from src.intake_provenance import inspect

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}", tags=["Intake provenance"]
)


class InspectionPage(BaseModel):
    availability: Literal["pending", "available", "failed", "deferred", "unavailable"]
    reason: str | None
    items: list[dict[str, Any]]
    next_cursor: str | None


def contract(resource):
    return dict(
        security=[{"OwnerCookie": []}],
        parameters=[
            {
                "name": name,
                "in": "path",
                "required": True,
                "schema": {"type": "string", "format": "uuid"},
            }
            for name in ("organization_id", resource)
        ]
        + [
            {
                "name": "limit",
                "in": "query",
                "schema": {
                    "type": "integer",
                    "default": 50,
                    "minimum": 1,
                    "maximum": 100,
                },
            },
            {
                "name": "cursor",
                "in": "query",
                "schema": {"type": "string", "maxLength": 2048},
            },
        ],
    )


RESPONSES = {
    status: {"model": IntakeErrorEnvelope} for status in (401, 403, 404, 422, 503)
}


@router.operation(
    "/batches/{batch_id}/audit-events",
    permission="read",
    methods=["GET"],
    response_model=InspectionPage,
    responses=RESPONSES,
    openapi_extra=contract("batch_id"),
)
def batch_history(request, connection, principal):
    return inspect(request, connection, principal, "audit")


@router.operation(
    "/documents/{document_id}/provenance",
    permission="read",
    methods=["GET"],
    response_model=InspectionPage,
    responses=RESPONSES,
    openapi_extra=contract("document_id"),
)
def document_provenance(request, connection, principal):
    return inspect(request, connection, principal, "provenance")
