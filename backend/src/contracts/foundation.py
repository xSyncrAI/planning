"""Planned wire components only: no routers, authentication or business writes."""

import re
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StrictBool,
    StrictStr,
    TypeAdapter,
    WithJsonSchema,
    model_validator,
)
from typing_extensions import TypeAliasType

UUID_PATTERN = r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}"
DECIMAL_PATTERN = r"-?(0|[1-9][0-9]*)(\.[0-9]+)?"


def exact_string(name, pattern, *, extra=None, transform=None):
    def validate(value):
        if not re.fullmatch(pattern, value):
            raise ValueError(f"Invalid {name}")
        return transform(value) if transform else value

    # End assertion also rejects final newlines for ECMA/Python schema consumers.
    schema = {"type": "string", "pattern": "^(?:" + pattern + r")$(?![\s\S])"}
    schema.update(extra or {})
    return TypeAliasType(
        name, Annotated[StrictStr, AfterValidator(validate), WithJsonSchema(schema)]
    )


def canonical_decimal(value):
    integer, dot, fraction = value.partition(".")
    fraction = fraction.rstrip("0")
    result = integer + ("." + fraction if fraction else "")
    return "0" if result in ("0", "-0") else result


def decimal_type(name, digits=None, scale=None):
    integer = (
        r"(0|[1-9][0-9]*)" if digits is None else rf"(0|[1-9][0-9]{{0,{digits - 1}}})"
    )
    fraction = r"(\.[0-9]+)?" if scale is None else rf"(\.[0-9]{{1,{scale}}}0*)?"
    return exact_string(name, "-?" + integer + fraction, transform=canonical_decimal)


def revision(value):
    if len(value) > 19 or int(value) > 9223372036854775807:
        raise ValueError("Revision exceeds signed bigint")
    return value


ApplicationId = exact_string("ApplicationId", UUID_PATTERN, extra={"format": "uuid"})
SourceIdentifier = exact_string("SourceIdentifier", r"[A-Za-z0-9_./-]{1,256}")
OpaqueKey = exact_string("OpaqueKey", r"[^\x00]{1,256}")
Revision = exact_string(
    "Revision",
    r"[1-9][0-9]{0,18}",
    transform=revision,
    extra={"x-maximum-integer-string": "9223372036854775807"},
)
Quantity = decimal_type("Quantity", 12, 3)
UnitPrice = decimal_type("UnitPrice", 12, 4)
StatedAmount = decimal_type("StatedAmount", 16, 2)
DerivedDecimal = decimal_type("DerivedDecimal")
Version = exact_string("Version", r"[^\x00\s]{1,256}")


def calendar(value):
    date.fromisoformat(value)
    return value


def utc(value):
    datetime.fromisoformat(value.replace("Z", "+00:00"))
    return value


CalendarDate = exact_string(
    "CalendarDate",
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}",
    transform=calendar,
    extra={"format": "date"},
)
UtcTimestamp = exact_string(
    "UtcTimestamp",
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]+)?Z",
    transform=utc,
    extra={"format": "date-time"},
)


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class ScalarValues(Closed):
    """A synthetic boundary example carrier, not an implemented endpoint payload."""

    application_id: ApplicationId
    source_identifier: SourceIdentifier
    opaque_key: OpaqueKey
    revision: Revision
    quantity: Quantity | None
    unit_price: UnitPrice | None
    stated_amount: StatedAmount | None
    derived_decimal: DerivedDecimal
    date: CalendarDate
    timestamp: UtcTimestamp


Processing = Literal["not_started", "queued", "running", "completed", "failed"]
AcceptedOutcome = Literal[
    "pending", "awaiting_review", "auto_cleared", "human_resolved"
]
Outcome = Literal[
    "pending", "awaiting_review", "auto_cleared", "human_resolved", "rejected"
]


class CaseState(Closed):
    case_id: ApplicationId
    case_version: Revision
    input_revision: Revision
    batch_context_version: Revision
    processing: Processing
    analysis_freshness: Literal["current", "stale"] | None
    current_outcome: Outcome | None
    last_accepted_outcome: AcceptedOutcome | None
    can_close: StrictBool

    @model_validator(mode="after")
    def consistent(self):
        if (self.analysis_freshness is None) != (self.last_accepted_outcome is None):
            raise ValueError("Freshness requires accepted analysis")
        if self.current_outcome == "rejected":
            if self.can_close:
                raise ValueError("Rejected is final, not closable")
            return self
        if self.analysis_freshness == "stale":
            if self.current_outcome is not None or self.can_close:
                raise ValueError("Stale has no current outcome or closure")
        elif self.analysis_freshness is None:
            if self.current_outcome != "pending" or self.can_close:
                raise ValueError("No accepted analysis means pending")
        elif self.current_outcome != self.last_accepted_outcome:
            raise ValueError("Current analysis outcome must match history")
        if self.can_close and (
            self.analysis_freshness != "current"
            or self.current_outcome not in ("auto_cleared", "human_resolved")
        ):
            raise ValueError("Closure requires current clearance/resolution")
        return self


class CheckObservation(Closed):
    check_id: ApplicationId
    execution_state: Literal["not_run", "pending", "processing_failed", "completed"]
    result: Literal["pass", "fail", "unable_to_evaluate", "not_applicable"] | None
    issue_category: Literal["business", "input", "unsupported"] | None
    failure_code: Version | None

    @model_validator(mode="after")
    def consistent(self):
        if (self.execution_state == "completed") != (self.result is not None):
            raise ValueError("Result exists exactly when completed")
        return self


PositiveInt = Annotated[int, Field(strict=True, gt=0, le=2147483647)]
Offset = Annotated[int, Field(strict=True, ge=0)]


class CsvLocation(Closed):
    """CSV citation; the header is record 1, so the first data row is record 2."""

    kind: Literal["csv"]
    record: Annotated[
        PositiveInt,
        Field(
            description=(
                "1-based physical CSV record number counting the header as record 1;"
                " a quoted field containing line breaks stays in one record."
            )
        ),
    ]
    column: Annotated[
        SourceIdentifier,
        Field(description="Header field name of the cited column."),
    ]


class PdfLocation(Closed):
    kind: Literal["pdf"]
    page: PositiveInt
    bboxes: (
        list[
            Annotated[
                list[Annotated[float, Field(allow_inf_nan=False)]],
                Field(min_length=4, max_length=4),
            ]
        ]
        | None
    ) = None


class EmlLocation(Closed):
    """EML citation using 0-based code-point offsets, start inclusive, end exclusive.

    Body offsets index the decoded body with CRLF and lone CR converted to LF.
    Header offsets index that field's raw value exactly as the email version
    stores it under its normalization version, excluding the name and colon.
    A name-only header location is valid only for a field occurring once
    (case-insensitive); a repeated field is not cited and is reported as
    ambiguous rather than resolved by choosing an occurrence.
    """

    kind: Literal["eml"]
    part: Literal["header", "body"]
    header_name: Annotated[
        SourceIdentifier | None,
        Field(description="Field name for a header citation; null for the body."),
    ]
    start: Annotated[
        Offset, Field(description="Inclusive code-point offset into the cited value.")
    ]
    end: Annotated[
        Offset, Field(description="Exclusive code-point offset into the cited value.")
    ]

    @model_validator(mode="after")
    def consistent(self):
        if self.end < self.start or (
            (self.part == "header") != (self.header_name is not None)
        ):
            raise ValueError("Invalid EML location")
        return self


class EvidenceReference(Closed):
    """Evidence citation; text_raw is the exact cited source text."""

    occurrence_id: ApplicationId
    document_id: ApplicationId
    source_record_id: ApplicationId | None
    source_record_key: OpaqueKey | None
    source_identifier: SourceIdentifier | None
    content_hash: Annotated[StrictStr, Field(pattern=r"^[0-9a-f]{64}$")]
    location: Annotated[
        CsvLocation | PdfLocation | EmlLocation, Field(discriminator="kind")
    ]
    text_raw: Annotated[
        StrictStr,
        Field(
            description=(
                "Exact cited text: the RFC 4180-parsed CSV field value, or the EML"
                " slice from start to end of the canonical body or stored header value."
            )
        ),
    ]
    text_normalized: StrictStr | None

    @model_validator(mode="after")
    def cited_span(self):
        location = self.location
        if isinstance(location, EmlLocation) and (
            len(self.text_raw) != location.end - location.start
        ):
            raise ValueError("EML text_raw must be the cited code-point slice")
        return self


class AnalysisMetadata(Closed):
    schema_version: Literal["1.0"]
    request_id: ApplicationId
    organization_id: ApplicationId
    batch_id: ApplicationId
    case_id: ApplicationId
    input_revision: Revision
    batch_context_version: Revision
    expected_case_version: Revision
    business_pack_id: Version
    pack_version: Version
    rule_version: Version
    graph_version: Version
    model_version: Version | None
    prompt_version: Version | None


ERROR_STATUSES = {
    "invalid_request": 400,
    "unauthenticated": 401,
    "forbidden": 403,
    "not_found": 404,
    "idempotency_conflict": 409,
    "version_conflict": 409,
    "validation_error": 422,
    "rate_limited": 429,
    "internal_error": 500,
    "upstream_failed": 502,
    "dependency_unavailable": 503,
    "dependency_timeout": 504,
}
ErrorCode = Literal[
    "invalid_request",
    "unauthenticated",
    "forbidden",
    "not_found",
    "idempotency_conflict",
    "version_conflict",
    "validation_error",
    "rate_limited",
    "internal_error",
    "upstream_failed",
    "dependency_unavailable",
    "dependency_timeout",
]


class FieldError(Closed):
    field: Annotated[StrictStr, Field(pattern=r"^[A-Za-z0-9_.\[\]-]{1,256}$")]
    code: SourceIdentifier


class BusinessError(Closed):
    code: ErrorCode
    correlation_id: ApplicationId
    details: list[FieldError] = Field(default_factory=list)


class ErrorEnvelope(Closed):
    error: BusinessError


class RetryIdentity(Closed):
    """Server-authorized context; not authority accepted from an HTTP client."""

    organization_id: ApplicationId
    intake_scope: Annotated[
        StrictStr, Field(pattern="^(owner-batch|client-request):" + UUID_PATTERN + "$")
    ]
    idempotency_key: OpaqueKey


class IntakeOccurrence(Closed):
    """Fully admitted intake: one document per listed file, in submitted order.

    Position i identifies the document admitted for position i of the payload's
    ordered file list, the list used for payload equality. A replay with the same
    retry identity and payload returns the same occurrence and identical list.
    Same-named or byte-identical files keep distinct entries. Admission
    establishes identity and mapping only, not scanning, validation or
    permission to parse; later quarantine or failure keeps the ID and position.
    Partial admission is outside this component's guarantee.
    """

    occurrence_id: ApplicationId
    document_ids: Annotated[
        list[ApplicationId],
        Field(
            description="Distinct document UUIDs in submitted file order.",
            json_schema_extra={"uniqueItems": True},
        ),
    ]

    @model_validator(mode="after")
    def distinct_documents(self):
        if len(set(self.document_ids)) != len(self.document_ids):
            raise ValueError("Each admitted file has a distinct document ID")
        return self


MODELS = [
    ScalarValues,
    CaseState,
    CheckObservation,
    EvidenceReference,
    AnalysisMetadata,
    ErrorEnvelope,
    RetryIdentity,
    IntakeOccurrence,
]
MODEL_MAP = {m.__name__: m for m in MODELS}


def export_foundation():
    components = {}
    for model in MODELS:
        schema = model.model_json_schema(ref_template="#/components/schemas/{model}")
        components.update(schema.pop("$defs", {}))
        components[model.__name__] = schema
    return {
        "openapi": "3.1.0",
        "info": {"title": "xSyncrAI Business Contract Foundation", "version": "1.0.0"},
        "x-contract-status": "planned",
        "x-owner": "application-api",
        "paths": {},
        "components": {"schemas": components},
        "x-error-statuses": ERROR_STATUSES,
        "x-semantic-validation": (
            "Examples also use model validators; "
            "JSON Schema alone does not prove cross-field invariants."
        ),
    }


def validate_component(name, value):
    return TypeAdapter(MODEL_MAP[name]).validate_python(value)
