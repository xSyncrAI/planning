"""Local skeleton contracts. No HTTP release or application Python dependency."""

import re
from datetime import date
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictStr, model_validator

Id = Annotated[
    StrictStr, Field(pattern=r"^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$")
]
Text = Annotated[StrictStr, Field(max_length=4096)]
Version = Annotated[StrictStr, Field(min_length=1, max_length=256, pattern=r"^\S+$")]
Revision = Annotated[StrictStr, Field(pattern=r"^[1-9][0-9]{0,18}$")]


class Closed(BaseModel):
    model_config = ConfigDict(
        extra="forbid", frozen=True, strict=True, revalidate_instances="always"
    )


class Metadata(Closed):
    schema_version: Literal["1.0"]
    request_id: Id
    organization_id: Id
    batch_id: Id
    case_id: Id
    input_revision: Revision
    batch_context_version: Revision
    expected_case_version: Revision
    business_pack_id: Literal["procure-to-pay"]
    pack_version: Literal["1.0"]
    rule_version: Literal["sample-v1"]
    graph_version: Literal["business-skeleton-v1"]
    model_version: None = None
    prompt_version: None = None

    @model_validator(mode="after")
    def revisions(self):
        for value in (
            self.input_revision,
            self.batch_context_version,
            self.expected_case_version,
        ):
            if int(value) > 9223372036854775807:
                raise ValueError("Revision exceeds bigint")
        return self


FieldName = Literal[
    "invoice_number",
    "invoice_date",
    "quantity",
    "unit",
    "unit_price",
    "line_amount",
    "tax",
    "shipping",
    "discount",
    "total",
]


class CsvLocation(Closed):
    kind: Literal["csv"] = "csv"
    record: Annotated[int, Field(ge=2, le=2147483647)]
    column: FieldName


class Source(Closed):
    reference_id: Id
    occurrence_id: Id
    document_id: Id
    source_record_id: Id
    source_record_key: Annotated[StrictStr, Field(min_length=1, max_length=256)]
    source_identifier: Annotated[StrictStr, Field(pattern=r"^[A-Za-z0-9_./-]{1,256}$")]
    content_hash: Annotated[StrictStr, Field(pattern=r"^[0-9a-f]{64}$")]
    location: CsvLocation
    text_raw: Text
    text_normalized: None = None

    def foundation(self):
        return self.model_dump(exclude={"reference_id"})


class Document(Closed):
    occurrence_id: Id
    document_id: Id
    content_hash: Annotated[StrictStr, Field(pattern=r"^[0-9a-f]{64}$")]
    profile: Literal["normalized-csv-v1"]
    parser_version: Literal["rfc4180-v1"]
    content: Annotated[StrictStr, Field(max_length=1048576)]


class Context(Closed):
    snapshot_id: Id
    line_id: Id
    supplier_id: Id | None
    po_line_id: Id | None
    receipt_quantity: Text
    invoice_registry: Annotated[tuple[Id, ...], Field(max_length=1000)]
    corrections: tuple[()] = ()


class BusinessRequest(Closed):
    metadata: Metadata
    context: Context
    documents: Annotated[tuple[Document, ...], Field(min_length=1, max_length=16)]
    sources: Annotated[tuple[Source, ...], Field(min_length=1, max_length=1000)]

    @model_validator(mode="after")
    def unique(self):
        rows = {(s.document_id, s.location.record) for s in self.sources}
        if len(rows) != 1:
            raise ValueError("Only one invoice source row is supported")
        columns = [s.location.column for s in self.sources]
        if len(columns) != len(set(columns)):
            raise ValueError("Duplicate invoice field")
        for values in (
            [d.document_id for d in self.documents],
            [s.reference_id for s in self.sources],
        ):
            if len(set(values)) != len(values):
                raise ValueError("Duplicate identity")
        return self


class ExtractedField(Closed):
    name: FieldName
    raw: Text
    reference_id: Id


class Extraction(Closed):
    fields: Annotated[tuple[ExtractedField, ...], Field(max_length=10)]

    @model_validator(mode="after")
    def unique(self):
        if len({f.name for f in self.fields}) != len(self.fields):
            raise ValueError("Duplicate field")
        return self


class ValidatedField(ExtractedField):
    value: Text | None
    finding: Literal["missing", "invalid", "unsupported"] | None
    method: Literal["deterministic"] = "deterministic"


class MatchInput(Closed):
    supplier_id: Id | None
    po_line_id: Id | None


class Suggestion(Closed):
    supplier_id: Id | None
    po_line_id: Id | None
    # Adapters cannot assert confirmation.


class Link(Suggestion):
    confirmed: Literal[False] = False
    method: Literal["stub"] = "stub"


class Observation(Closed):
    check_id: Id
    execution_state: Literal["not_run", "pending", "processing_failed", "completed"]
    result: Literal["pass", "fail", "unable_to_evaluate", "not_applicable"] | None
    issue_category: Literal["business", "input", "unsupported"] | None
    failure_code: Version | None
    check_type: Literal["line_arithmetic", "po_compatibility"]
    method: Literal["computed", "stub"]
    case_id: Id
    line_id: Id
    participants: tuple[Id, ...]
    compared_values: tuple[Text, ...]
    tolerance: Literal["0"] = "0"
    references: tuple[Id, ...]

    @model_validator(mode="after")
    def consistent(self):
        if (self.execution_state == "completed") != (self.result is not None):
            raise ValueError("Result exists exactly when completed")
        return self

    def foundation(self):
        return self.model_dump(
            include={
                "check_id",
                "execution_state",
                "result",
                "issue_category",
                "failure_code",
            }
        )


class Derived(Closed):
    reference_id: Id
    snapshot_id: Id
    batch_context_version: Revision
    rule_version: Version
    operation: Literal["quantity_times_unit_price"]
    value: Text
    inputs: tuple[Id, ...]


class Analysis(Closed):
    review_blockers: tuple[Text, ...]
    clearance_eligible: Literal[False] = False


class Claim(Closed):
    check_id: Id
    result: Literal["pass", "fail", "unable_to_evaluate", "not_applicable"] | None


class Explanation(Closed):
    # Closed structured claims avoid accepting unsupported free-form assertions.
    claims: tuple[Claim, ...]
    method: Literal["stub", "deterministic_fallback"]


class ExplainInput(Closed):
    claims: tuple[Claim, ...]


class Attempt(Closed):
    stage: Literal["extract", "match", "explain"]
    number: Annotated[int, Field(ge=1, le=2)]
    timeout_seconds: Annotated[float, Field(gt=0, le=30)]
    outcome: Version
    provider: Literal["credential-free-stub"] = "credential-free-stub"
    model_version: None = None
    prompt_version: None = None


class Execution(Closed):
    attempt_id: Id
    attempts: Annotated[tuple[Attempt, ...], Field(max_length=6)]
    steps: tuple[Version, ...]


class BusinessResult(Closed):
    demonstration: Literal[True] = True
    status: Literal["completed"] = "completed"
    metadata: Metadata
    fields: tuple[ValidatedField, ...]
    links: Link
    checks: tuple[Observation, ...]
    analysis: Analysis
    explanation: Explanation
    execution: Execution
    lineage: tuple[Derived, ...]
    sources: tuple[Source, ...]
    warnings: tuple[Text, ...]


def typed_value(name: str, raw: str) -> str | None:
    """Fixture capacity/scale without rounding input; keep raw on invalid data."""
    if not raw:
        return None
    numeric = {
        "quantity": (12, 3),
        "unit_price": (12, 4),
        "line_amount": (16, 2),
        "tax": (16, 2),
        "shipping": (16, 2),
        "discount": (16, 2),
        "total": (16, 2),
    }
    if name in numeric:
        digits, scale = numeric[name]
        if not re.fullmatch(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?", raw):
            return None
        integer, _, fraction = raw.lstrip("-").partition(".")
        if len(integer) > digits or len(fraction.rstrip("0")) > scale:
            return None
        value = raw.rstrip("0").rstrip(".") if "." in raw else raw
        return "0" if Decimal(raw) == 0 else value
    if name == "invoice_date":
        try:
            if date.fromisoformat(raw).isoformat() != raw:
                return None
        except ValueError:
            return None
    return raw


def field_finding(name: str, raw: str) -> str | None:
    value = typed_value(name, raw)
    if value is None:
        return "missing" if not raw else "invalid"
    if name == "unit" and value != "EA":
        return "unsupported"
    if name in {"quantity", "unit_price"} and Decimal(value) <= 0:
        return "unsupported"
    if name in {"line_amount", "tax", "shipping", "discount", "total"} and (
        Decimal(value) < 0
    ):
        return "unsupported"
    return None
