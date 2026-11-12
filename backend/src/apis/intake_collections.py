"""Organization collection read routes."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from src.apis.intake import ERRORS, Batch, NormalizationState, ValidationState
from src.authorization import AccessDenied, OwnerRouter
from src.intake_collections import collect

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}", tags=["Owner intake"]
)


class BatchRow(Batch):
    created_at: datetime


class DocumentRow(BaseModel):
    id: UUID
    organization_id: UUID
    batch_id: UUID
    batch_name: str
    occurrence_id: UUID
    ordinal: int
    filename: str
    media_type: str | None
    byte_count: int
    created_at: datetime
    state: Literal["staged", "quarantined", "validated", "failed", "finalized"]
    failure_code: str | None
    validation: ValidationState | None
    normalization: NormalizationState | None
    disposition: Literal["unfinalized", "included", "excluded"]


class BatchPage(BaseModel):
    items: list[BatchRow]
    next_cursor: str | None


class DocumentPage(BaseModel):
    items: list[DocumentRow]
    next_cursor: str | None


def read(request, c, p, kind):
    query = request.query_params
    if len(query.multi_items()) != len(query):
        raise AccessDenied(422, "invalid_intake")
    result = collect(c, p, query, kind)
    if kind == "documents":
        status = getattr(getattr(request.app.state, "validator", None), "status", None)
        if status in ("scanner_unavailable", "dependency_unavailable"):
            for row in result["items"]:
                if row["validation"] and row["validation"]["state"] == "pending":
                    row["validation"]["reason"] = status
    # OwnerRouter returns raw JSON; explicitly validate and whitelist the projection.
    return (
        (BatchPage if kind == "batches" else DocumentPage)
        .model_validate(result)
        .model_dump(mode="json")
    )


def parameters(documents=False):
    result = [
        {
            "name": "limit",
            "in": "query",
            "schema": {"type": "integer", "minimum": 1, "maximum": 100, "default": 25},
        },
        {
            "name": "cursor",
            "in": "query",
            "schema": {"type": "string", "maxLength": 1024},
        },
    ]
    if documents:
        result.append(
            {
                "name": "batch_id",
                "in": "query",
                "schema": {"type": "string", "format": "uuid"},
            }
        )
    return {"parameters": result}


@router.operation(
    "/batches",
    permission="read",
    methods=["GET"],
    responses={200: {"model": BatchPage}, **ERRORS},
    openapi_extra=parameters(),
)
def batches(request, c, p):
    return read(request, c, p, "batches")


@router.operation(
    "/documents",
    permission="read",
    methods=["GET"],
    responses={200: {"model": DocumentPage}, **ERRORS},
    openapi_extra=parameters(True),
)
def documents(request, c, p):
    return read(request, c, p, "documents")
