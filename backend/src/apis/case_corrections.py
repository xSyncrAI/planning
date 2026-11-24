"""Owner correction commands and bounded revision/correction inspection."""

# SQL clauses are kept intact for review.
# ruff: noqa: E501

import asyncio
import json
from datetime import datetime
from decimal import Decimal
from typing import Generic, Literal, TypeVar
from urllib.parse import urlencode
from uuid import UUID

from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, Field, model_validator

from src import case_corrections as service
from src.apis.accounts import single
from src.apis.cases import response
from src.apis.intake_provenance import contract
from src.authorization import AccessDenied, OwnerRouter
from src.case_inspection import cursor, encode, get_case, identifier, query
from src.case_models import PageContext
from src.correction_models import (
    BODY_LIMIT,
    CorrectionCommand,
    CorrectionReceipt,
    parse_command,
)

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}/cases", tags=["Case corrections"]
)


class CorrectionError(BaseModel):
    code: Literal[
        "unauthenticated",
        "forbidden",
        "not_found",
        "validation_error",
        "version_conflict",
        "idempotency_conflict",
        "case_not_editable",
        "dependency_unavailable",
        "invalid_request",
        "invalid_case_query",
        "transfer_timeout",
        "unsupported_media_type",
    ]
    correlation_id: UUID
    details: list[dict] = Field(max_length=0)


class CorrectionErrorEnvelope(BaseModel):
    error: CorrectionError


T = TypeVar("T")


class CorrectionPage(BaseModel, Generic[T]):
    items: list[T] = Field(max_length=100)
    next_cursor: str | None = Field(max_length=4096)
    next_url: str | None = Field(max_length=4096)


class LinkValue(BaseModel):
    id: UUID | None
    line_id: UUID | None
    state: Literal["candidate", "confirmed", "rejected"]
    method: str | None = Field(max_length=4096)
    supplier_version_id: UUID | None
    po_version_id: UUID | None
    po_line_version_id: UUID | None
    receipt_version_id: UUID | None
    email_version_id: UUID | None


class OperationValue(BaseModel):
    id: UUID
    ordinal: int = Field(ge=1, le=10000)
    target: str = Field(max_length=256)
    before_value: str | int | LinkValue | None
    after_value: str | int | LinkValue | None
    replacement_raw: str | None = Field(max_length=4096)
    citation_ids: list[UUID] = Field(min_length=1, max_length=32)
    provenance_ids: list[UUID] = Field(max_length=32)


class CorrectionSummary(BaseModel):
    id: UUID
    created_at: datetime
    actor_id: UUID
    changed: bool
    base_revision_id: UUID
    revision_id: UUID
    receipt: CorrectionReceipt


class RevisionHeader(BaseModel):
    id: UUID
    revision: int = Field(ge=1)
    invoice_number: str | None = Field(max_length=256)
    supplier_id: str | None = Field(max_length=256)
    supplier_name: str | None = Field(max_length=4096)
    remit_to_address: str | None = Field(max_length=4096)
    po_number: str | None = Field(max_length=256)
    invoice_date: str | None = Field(max_length=10)
    currency: str | None = Field(max_length=256)
    tax: str | None = Field(max_length=64)
    shipping: str | None = Field(max_length=64)
    discount: str | None = Field(max_length=64)
    invoice_total: str | None = Field(max_length=64)
    changed_by: UUID | None
    created_at: datetime
    link_membership_quality: Literal["current", "legacy_current", "unknown"] | None
    lines_url: str = Field(max_length=4096)
    evidence_url: str = Field(max_length=4096)


class RevisionLine(BaseModel):
    id: UUID
    line_id: UUID
    line_number: int | None
    po_line_number: int | None
    item_code: str | None = Field(max_length=256)
    quantity: str | None = Field(max_length=64)
    unit: str | None = Field(max_length=256)
    unit_price: str | None = Field(max_length=64)
    line_amount: str | None = Field(max_length=64)


class CorrectionDetail(BaseModel):
    id: UUID
    actor_id: UUID
    authority_reference: str = Field(max_length=256)
    created_at: datetime
    changed: bool
    base_revision_id: UUID
    revision_id: UUID
    rationale_url: str = Field(max_length=4096)
    receipt: CorrectionReceipt
    operations: CorrectionPage[OperationValue]


class ValueFragment(BaseModel):
    text: str = Field(max_length=4096)
    offset: int
    next_offset: int | None
    next_url: str | None
    encoding: str


class CorrectionSource(BaseModel):
    id: UUID
    document_id: UUID
    record_number: int | None = Field(ge=2)
    value: str = Field(max_length=1024)
    truncated: bool
    location_kind: Literal["csv", "pdf"] = "csv"
    page: Literal[1] | None = None
    purpose: Literal["field_value", "prepared_region", "document_anchor"] = (
        "field_value"
    )

    @model_validator(mode="after")
    def source_shape(self):
        if self.location_kind == "csv":
            if (
                self.record_number is None
                or self.page is not None
                or self.purpose != "field_value"
            ):
                raise ValueError("invalid_csv_correction_source")
        elif (
            self.record_number is not None
            or self.page != 1
            or self.purpose == "field_value"
        ):
            raise ValueError("invalid_pdf_correction_source")
        return self


class CorrectionSources(BaseModel):
    context: PageContext
    field: str
    line_id: UUID | None
    items: list[CorrectionSource] = Field(max_length=100)
    has_more: bool


ERRORS = {
    s: {"model": CorrectionErrorEnvelope}
    for s in (401, 403, 404, 408, 409, 413, 415, 422, 503)
}


def preflight(request, c, p):
    service.owner(p)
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
        case = identifier(request.path_params["case_id"])
        value = await run(lambda c, p: service.apply(c, p, case, command))
        # JSON strict mode accepts the wire UUID representation.
        value = CorrectionReceipt.model_validate_json(json.dumps(value)).model_dump(
            mode="json"
        )
        return response(
            CorrectionReceipt, CorrectionReceipt.model_validate_json(json.dumps(value))
        )
    except TimeoutError:
        raise AccessDenied(408, "transfer_timeout") from None


def command_schema():
    schema = CorrectionCommand.model_json_schema()
    definitions = schema.pop("$defs", {})

    def expand(value):
        if isinstance(value, dict):
            if "$ref" in value:
                return expand(definitions[value["$ref"].split("/")[-1]])
            return {k: expand(v) for k, v in value.items()}
        if isinstance(value, list):
            return [expand(v) for v in value]
        return value

    return expand(schema)


def command_contract():
    extra = contract("case_id")
    extra["parameters"] = [p for p in extra["parameters"] if p["in"] == "path"]
    extra["parameters"].extend(
        [
            dict(
                name="Origin",
                **{"in": "header"},
                required=True,
                schema=dict(type="string"),
            ),
            dict(
                name="X-CSRF-Token",
                **{"in": "header"},
                required=True,
                schema=dict(type="string", pattern="^[A-Za-z0-9_-]{43}$"),
            ),
        ]
    )
    return extra


router.streaming(
    "/{case_id}/corrections",
    prepare=preflight,
    transfer=transfer,
    responses={200: {"model": CorrectionReceipt}, **ERRORS},
    openapi_extra={
        **command_contract(),
        "requestBody": {
            "required": True,
            "content": {"application/json": {"schema": command_schema()}},
        },
    },
)


def page(request, c, p, row, kind, command=None, revision=None):
    limit, q = query(request)
    identity = [str(row["revision_id"]), str(row["version"])]
    binding = [
        str(p.organization_id),
        str(row["id"]),
        kind,
        str(command),
        str(revision),
    ]
    after = cursor(q.get("cursor"), binding, identity)
    params = dict(org=p.organization_id, case=row["id"], limit=limit + 1)
    if kind == "corrections":
        sql = "SELECT id,created_at,actor_id,changed,base_revision_id,revision_id,receipt FROM app.case_correction_commands WHERE organization_id=:org AND case_id=:case"
        order = "created_at,id"

        def key(r):
            return [r["created_at"].isoformat(), str(r["id"])]
    elif kind == "operations":
        sql = "SELECT id,ordinal,target,before_value,after_value,replacement_raw,citation_ids,ARRAY(SELECT p.provenance_id FROM app.case_correction_provenance p WHERE p.organization_id=o.organization_id AND p.operation_id=o.id ORDER BY p.provenance_id) AS provenance_ids FROM app.case_correction_operations o WHERE organization_id=:org AND case_id=:case AND command_id=:command"
        params["command"] = command
        order = "ordinal,id"

        def key(r):
            return [r["ordinal"], str(r["id"])]
    elif kind == "revision_lines":
        sql = "SELECT id,line_id,line_number,po_line_number,item_code,quantity::text,unit,unit_price::text,line_amount::text FROM app.case_line_revisions WHERE organization_id=:org AND case_id=:case AND case_revision_id=:revision"
        params["revision"] = revision
        order = "line_id,id"

        def key(r):
            return [str(r["line_id"]), str(r["id"])]
    else:
        sql = "SELECT e.id,e.line_id,e.state,e.method,e.supplier_version_id,e.po_version_id,e.po_line_version_id,e.receipt_version_id,e.email_version_id FROM app.evidence_links e JOIN app.case_revision_evidence_links m ON m.organization_id=e.organization_id AND m.link_id=e.id WHERE m.organization_id=:org AND m.case_id=:case AND m.revision_id=:revision"
        params["revision"] = revision
        order = "e.id"

        def key(r):
            return [str(r["id"])]

    if after:
        if not isinstance(after, list) or len(after) != len(order.split(",")):
            raise AccessDenied(422, "invalid_case_query")
        casts = (
            ["timestamptz", "uuid"]
            if kind == "corrections"
            else ["integer", "uuid"]
            if kind == "operations"
            else ["uuid"] * len(after)
        )
        try:
            for value, cast in zip(after, casts, strict=True):
                if cast == "uuid":
                    UUID(value)
                elif cast == "integer":
                    if type(value) is not int or not 1 <= value <= 10000:
                        raise ValueError()
                elif datetime.fromisoformat(value).tzinfo is None:
                    raise ValueError()
        except (ValueError, TypeError, AttributeError):
            raise AccessDenied(422, "invalid_case_query") from None
        sql += (
            " AND ("
            + order
            + ")>("
            + ",".join(f"CAST(:a{i} AS {cast})" for i, cast in enumerate(casts))
            + ")"
        )
        params.update({f"a{i}": v for i, v in enumerate(after)})
    values = service.rows(c, sql + " ORDER BY " + order + " LIMIT :limit", **params)
    token = (
        encode([1, binding, identity, key(values[limit - 1])])
        if len(values) > limit
        else None
    )
    return dict(
        items=jsonable_encoder(values[:limit], custom_encoder={Decimal: str}),
        next_cursor=token,
        next_url=str(request.url.path)
        + "?"
        + urlencode(dict(limit=limit, cursor=token))
        if token
        else None,
    )


def read_options(model, *resources, collection=True):
    extra = contract("case_id")
    if not collection:
        extra["parameters"] = [p for p in extra["parameters"] if p["in"] == "path"]
    extra["parameters"].extend(
        dict(
            name=name,
            **{"in": "path"},
            required=True,
            schema=dict(type="string", format="uuid"),
        )
        for name in resources
    )
    return dict(
        permission="read",
        methods=["GET"],
        read_snapshot=True,
        response_model=model,
        responses=ERRORS,
        openapi_extra=extra,
    )


def source_options():
    options = read_options(CorrectionSources, collection=False)
    options["openapi_extra"]["parameters"].extend(
        [
            dict(
                name="field",
                **{"in": "query"},
                required=True,
                schema=dict(type="string"),
            ),
            dict(
                name="line_id",
                **{"in": "query"},
                required=False,
                schema=dict(type="string", format="uuid"),
            ),
        ]
    )
    return options


@router.operation("/{case_id}/correction-sources", **source_options())
def correction_sources(request, c, p):
    service.owner(p)
    case = identifier(request.path_params["case_id"])
    params = dict(request.query_params)
    if (
        set(params) - {"field", "line_id"}
        or "field" not in params
        or len(request.query_params.multi_items()) != len(params)
    ):
        raise AccessDenied(422, "invalid_case_query")
    line = identifier(params["line_id"]) if "line_id" in params else None
    row = get_case(c, p, case)
    if row["rejected_at"]:
        raise AccessDenied(409, "case_not_editable")
    items = service.field_sources(
        c, p.organization_id, case, row["revision_id"], params["field"], line
    )
    if items:
        service.citations(
            c, p.organization_id, row["batch_id"], [item["id"] for item in items]
        )
    return response(
        CorrectionSources,
        dict(
            context=dict(
                input_revision=str(row["input_revision"]),
                case_version=str(row["version"]),
                accepted_result_id=row["accepted_result_id"],
                analysis_current=bool(row["accepted_result_id"])
                and not row["accepted_is_stale"],
            ),
            field=params["field"],
            line_id=line,
            items=items[:100],
            has_more=len(items) > 100,
        ),
        exclude_unset=True,
    )


@router.operation(
    "/{case_id}/corrections", **read_options(CorrectionPage[CorrectionSummary])
)
def corrections(request, c, p):
    row = get_case(c, p, identifier(request.path_params["case_id"]))
    return response(
        CorrectionPage[CorrectionSummary], page(request, c, p, row, "corrections")
    )


def command_row(request, c, p):
    row = get_case(c, p, identifier(request.path_params["case_id"]))
    values = service.rows(
        c,
        "SELECT * FROM app.case_correction_commands WHERE organization_id=:org AND case_id=:case AND id=:id",
        org=p.organization_id,
        case=row["id"],
        id=identifier(request.path_params["command_id"]),
    )
    if not values:
        raise AccessDenied(404, "not_found")
    return row, values[0]


@router.operation(
    "/{case_id}/corrections/{command_id}",
    **read_options(CorrectionDetail, "command_id", collection=False),
)
def correction_detail(request, c, p):
    if request.query_params:
        raise AccessDenied(422, "invalid_case_query")
    row, value = command_row(request, c, p)
    value["rationale_url"] = request.url.path + "/rationale"
    # Initial operations use an independently traversable collection URL.
    value["operations"] = dict(
        items=[], next_cursor=None, next_url=request.url.path + "/operations"
    )
    return response(CorrectionDetail, value)


@router.operation(
    "/{case_id}/corrections/{command_id}/operations",
    **read_options(CorrectionPage[OperationValue], "command_id"),
)
def correction_operations(request, c, p):
    row, command = command_row(request, c, p)
    return response(
        CorrectionPage[OperationValue],
        page(request, c, p, row, "operations", command=command["id"]),
    )


@router.operation(
    "/{case_id}/corrections/{command_id}/rationale",
    **read_options(ValueFragment, "command_id", collection=False),
)
def correction_rationale(request, c, p):
    _, command = command_row(request, c, p)
    if request.query_params:
        raise AccessDenied(422, "invalid_case_query")
    return response(
        ValueFragment,
        dict(
            text=command["rationale"],
            offset=0,
            next_offset=None,
            next_url=None,
            encoding="text",
        ),
    )


@router.operation(
    "/{case_id}/revisions/{revision_id}",
    **read_options(CorrectionPage[RevisionHeader], "revision_id", collection=False),
)
def revision_detail(request, c, p):
    if request.query_params:
        raise AccessDenied(422, "invalid_case_query")
    row = get_case(c, p, identifier(request.path_params["case_id"]))
    revision = identifier(request.path_params["revision_id"])
    values = service.rows(
        c,
        "SELECT r.id,r.revision,r.invoice_number,r.supplier_id,r.supplier_name,r.remit_to_address,r.po_number,r.invoice_date::text,r.currency,r.tax::text,r.shipping::text,r.discount::text,r.invoice_total::text,r.changed_by,r.created_at,s.quality AS link_membership_quality FROM app.case_revisions r LEFT JOIN app.case_revision_link_sets s ON s.organization_id=r.organization_id AND s.case_id=r.case_id AND s.revision_id=r.id WHERE r.organization_id=:org AND r.case_id=:case AND r.id=:rev",
        org=p.organization_id,
        case=row["id"],
        rev=revision,
    )
    if not values:
        raise AccessDenied(404, "not_found")
    values[0].update(
        lines_url=request.url.path + "/lines",
        evidence_url=request.url.path + "/evidence",
    )
    return response(
        CorrectionPage[RevisionHeader],
        dict(items=values, next_cursor=None, next_url=None),
    )


def register_revision_collection(kind):
    model = CorrectionPage[RevisionLine if kind == "lines" else LinkValue]

    @router.operation(
        "/{case_id}/revisions/{revision_id}/" + kind,
        **read_options(model, "revision_id"),
    )
    def read(request, c, p):
        row = get_case(c, p, identifier(request.path_params["case_id"]))
        revision = identifier(request.path_params["revision_id"])
        if not service.scalar(
            c,
            "SELECT EXISTS(SELECT 1 FROM app.case_revisions WHERE organization_id=:org AND case_id=:case AND id=:rev)",
            org=p.organization_id,
            case=row["id"],
            rev=revision,
        ):
            raise AccessDenied(404, "not_found")
        return response(
            model,
            page(request, c, p, row, "revision_" + kind, revision=revision),
        )


for kind in ("lines", "evidence"):
    register_revision_collection(kind)
