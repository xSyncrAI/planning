"""Owner-only read projections for supported correction targets."""

from typing import Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src import link_discovery as service
from src.apis.case_corrections import read_options
from src.apis.cases import response
from src.authorization import OwnerRouter
from src.case_inspection import identifier

Relation = Literal["supplier", "po", "po_line", "receipt", "email"]


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LinkContext(Closed):
    case_id: UUID
    case_version: str = Field(pattern=r"^[1-9][0-9]{0,18}$")
    input_revision: str = Field(pattern=r"^[1-9][0-9]{0,18}$")
    batch_context_generation: str = Field(pattern=r"^[1-9][0-9]{0,18}$")
    relation: Relation
    line_id: UUID | None


class LinkTarget(Closed):
    id: UUID
    document_id: UUID
    source_record_id: UUID
    label: str = Field(max_length=512)
    can_confirm: bool
    blocked_reason: str | None = Field(max_length=80)
    link_id: UUID | None
    state: Literal["candidate", "confirmed", "rejected"] | None


class LinkCitation(Closed):
    id: UUID
    document_id: UUID
    field_path: str = Field(max_length=4096)
    location_kind: Literal["csv", "pdf", "eml_header", "eml_body"]
    record_number: int | None
    column_name: str | None = Field(max_length=4096)
    page: int | None
    header_name: str | None = Field(max_length=4096)
    char_start: int | None
    char_end: int | None
    excerpt: str = Field(max_length=1024)
    incomplete: bool


T = TypeVar("T")


class LinkPage(Closed, Generic[T]):
    context: LinkContext
    items: list[T] = Field(max_length=100)
    next_cursor: str | None = Field(max_length=4096)
    next_url: str | None = Field(max_length=4096)


router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}/cases", tags=["Case relationships"]
)


def options(model, citations=False):
    value = read_options(model)
    params = value["openapi_extra"]["parameters"]
    for param in params:
        if param["name"] == "limit":
            param["schema"]["default"] = 25
        elif param["name"] == "cursor":
            param["schema"]["maxLength"] = 4096
    if citations:
        for name, schema in (
            ("relation", {"type": "string", "enum": list(Relation.__args__)}),
            ("target_id", {"type": "string", "format": "uuid"}),
        ):
            params.append(
                dict(name=name, **{"in": "path"}, required=True, schema=schema)
            )
    else:
        params.append(
            dict(
                name="relation",
                **{"in": "query"},
                required=True,
                schema={"type": "string", "enum": list(Relation.__args__)},
            )
        )
        params.append(
            dict(
                name="q",
                **{"in": "query"},
                schema={"type": "string", "minLength": 1, "maxLength": 200},
            )
        )
    params.append(
        dict(
            name="line_id",
            **{"in": "query"},
            schema={"type": "string", "format": "uuid"},
        )
    )
    return value


@router.operation("/{case_id}/link-targets", **options(LinkPage[LinkTarget]))
def targets(request, c, p):
    return response(
        LinkPage[LinkTarget],
        service.discover(request, c, p, identifier(request.path_params["case_id"])),
    )


@router.operation(
    "/{case_id}/link-targets/{relation}/{target_id}/citations",
    **options(LinkPage[LinkCitation], True),
)
def citations(request, c, p):
    return response(
        LinkPage[LinkCitation],
        service.discover(
            request,
            c,
            p,
            identifier(request.path_params["case_id"]),
            request.path_params["relation"],
            identifier(request.path_params["target_id"]),
        ),
    )
