"""Authorized original evidence content, never public static files."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel
from starlette.responses import Response

from src.authorization import OwnerRouter
from src.contracts.foundation import FieldError
from src.evidence_content import ContentLease, content_response, document_uuid, prepare

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}/documents",
    tags=["Evidence content"],
)


class ContentError(BaseModel):
    code: Literal[
        "unauthenticated",
        "forbidden",
        "not_found",
        "dependency_unavailable",
        "evidence_unavailable",
    ]
    correlation_id: UUID
    details: list[FieldError]


class ContentErrorEnvelope(BaseModel):
    error: ContentError


@router.operation(
    "/{document_id}/content",
    permission="read",
    methods=["GET"],
    resource=ContentLease,
    response_class=Response,
    openapi_extra={
        "security": [{"OwnerCookie": []}],
        "parameters": [
            {
                "name": name,
                "in": "path",
                "required": True,
                "schema": {"type": "string", "format": "uuid"},
            }
            for name in ("organization_id", "document_id")
        ],
    },
    responses={
        200: {
            "description": "Verified original evidence",
            "content": {
                media: {"schema": {"type": "string", "format": "binary"}}
                for media in ("application/pdf", "text/plain", "text/csv")
            },
            "headers": {
                name: {"schema": {"type": "string"}}
                for name in (
                    "Content-Type",
                    "Content-Length",
                    "Content-Disposition",
                    "Cache-Control",
                    "X-Content-Type-Options",
                    "Referrer-Policy",
                    "Content-Security-Policy",
                )
            },
        },
        **{
            status: {"model": ContentErrorEnvelope}
            for status in (401, 403, 404, 409, 503)
        },
    },
)
def retrieve_content(request, connection, principal):
    body, row = prepare(
        connection,
        principal,
        request.app.state.settings.intake_quarantine_root,
        document_uuid(request.path_params["document_id"]),
        request.state.content_lease.deadline,
    )
    return content_response(body, row)
