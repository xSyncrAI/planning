"""Closed local extraction contracts; not an HTTP release or authorization token."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, StrictStr, model_validator

from src.contracts.business import Closed, Id, Revision

Raw = Annotated[StrictStr, Field(max_length=100000)]
Name = Literal[
    "source_invoice_record_id",
    "invoice_number",
    "supplier_id",
    "supplier_name",
    "remit_to_address",
    "po_number",
    "invoice_date",
    "currency",
    "tax",
    "shipping",
    "discount",
    "invoice_total",
    "line_number",
    "po_line_number",
    "item_code",
    "quantity",
    "unit",
    "unit_price",
    "line_amount",
]


class Identity(Closed):
    request_id: Id
    organization_id: Id
    case_id: Id
    input_revision: Revision
    batch_context_version: Revision
    snapshot_id: Id

    @model_validator(mode="after")
    def capacities(self):
        if any(
            int(v) > 9223372036854775807
            for v in (self.input_revision, self.batch_context_version)
        ):
            raise ValueError("revision_out_of_range")
        return self


class Location(Closed):
    kind: Literal["csv", "eml", "pdf"]
    record: int | None = None
    column: str | None = None
    page: int | None = None
    region: str | None = None
    part: Literal["header", "body"] | None = None
    header_name: str | None = None
    start: int | None = None
    end: int | None = None

    @model_validator(mode="after")
    def shape(self):
        present = {k for (k, v) in self.model_dump().items() if v is not None}
        if self.kind == "csv":
            if not (present == {"kind", "record", "column"} and self.record >= 2):
                raise ValueError("invalid_extraction_contract")
        elif self.kind == "pdf":
            if not (
                present == {"kind", "page", "region", "start", "end"} and self.page == 1
            ):
                raise ValueError("invalid_extraction_contract")
            if not 0 <= self.start < self.end:
                raise ValueError("invalid_extraction_contract")
        else:
            if not present == {"kind", "part", "start", "end"} | (
                {"header_name"} if self.part == "header" else set()
            ):
                raise ValueError("invalid_extraction_contract")
            if not (self.part is not None and 0 <= self.start <= self.end):
                raise ValueError("invalid_extraction_contract")
        return self


class Citation(Closed):
    document_id: Id
    occurrence_id: Id
    source_record_id: Id
    content_hash: Annotated[str, Field(pattern="^[0-9a-f]{64}$")]
    location: Location
    text_raw: Raw


class Finding(Closed):
    field_path: str
    category: Literal["input", "structure", "unsupported", "uncertainty"]
    code: str
    raw_value: Raw | None


class RawHeader(Closed):
    name: str
    value: Raw


class NormalizedRecord(Closed):
    source_record_id: Id
    kind: Literal["invoice", "supplier", "po", "receipt", "email"]
    record: Annotated[int, Field(ge=2, le=100000)]
    group: str | None
    fields: dict[str, Raw]
    values: dict[str, str | int | None]
    classifications: dict[str, str]
    findings: tuple[Finding, ...]
    references: tuple[Citation, ...]
    normalization_version: Literal["structured-v1", "eml-v1"]
    headers_raw: tuple[RawHeader, ...] = ()


class Document(Closed):
    document_id: Id
    occurrence_id: Id
    organization_id: Id
    snapshot_id: Id
    content_hash: Annotated[str, Field(pattern="^[0-9a-f]{64}$")]
    profile: Literal["csv", "eml", "pdf", "txt"]
    content: Annotated[str, Field(max_length=14000000)]
    records: Annotated[tuple[NormalizedRecord, ...], Field(max_length=1000)] = ()


class Correction(Closed):
    correction_id: Id
    organization_id: Id
    case_id: Id
    input_revision: Revision
    field_path: str
    replacement_raw: Raw
    actor_id: Id
    authority_reference: Annotated[
        str, Field(min_length=1, max_length=256, pattern=r"^\S+$")
    ]
    recorded_at: str

    @model_validator(mode="after")
    def timestamp(self):
        if not datetime.fromisoformat(self.recorded_at).tzinfo is not None:
            raise ValueError("invalid_extraction_contract")
        return self


class ExtractionRequest(Closed):
    schema_version: Literal["extraction-v1"]
    identity: Identity
    invoice_document_id: Id
    invoice_group: str | None = None
    documents: Annotated[tuple[Document, ...], Field(min_length=1, max_length=16)]
    corrections: Annotated[tuple[Correction, ...], Field(max_length=1000)] = ()

    @model_validator(mode="after")
    def membership(self):
        if not len({d.document_id for d in self.documents}) == len(self.documents):
            raise ValueError("invalid_extraction_contract")
        if not sum((d.profile == "pdf" for d in self.documents)) <= 1:
            raise ValueError("invalid_extraction_contract")
        if self.invoice_document_id not in {d.document_id for d in self.documents}:
            raise ValueError("invalid_extraction_contract")
        ids = []
        for d in self.documents:
            if not (d.organization_id, d.snapshot_id) == (
                self.identity.organization_id,
                self.identity.snapshot_id,
            ):
                raise ValueError("invalid_extraction_contract")
            ids.extend((r.source_record_id for r in d.records))
        if not len(ids) == len(set(ids)):
            raise ValueError("invalid_extraction_contract")
        if not len({c.correction_id for c in self.corrections}) == len(
            self.corrections
        ):
            raise ValueError("invalid_extraction_contract")
        if not len({c.field_path for c in self.corrections}) == len(self.corrections):
            raise ValueError("invalid_extraction_contract")
        for c in self.corrections:
            if not (c.organization_id, c.case_id, c.input_revision) == (
                self.identity.organization_id,
                self.identity.case_id,
                self.identity.input_revision,
            ):
                raise ValueError("invalid_extraction_contract")
        return self


class ProposalField(Closed):
    """Provider output quotes evidence only; typed values are computed locally."""

    field_path: str
    raw: Raw | None
    uncertain: bool
    references: tuple[Citation, ...]


class Proposal(Closed):
    fields: Annotated[tuple[ProposalField, ...], Field(max_length=1000)]


class ValidatedField(Closed):
    field_path: str
    original: ProposalField
    original_findings: tuple[Finding, ...]
    value: str | int | None
    status: str
    findings: tuple[Finding, ...]
    correction: Correction | None
    method: Literal["correction", "normalized", "openai", "anthropic", "scripted"]


class ProviderRecord(Closed):
    requested_model: str
    returned_model: str | None
    prompt_version: str
    input_tokens: int | None
    output_tokens: int | None
    status: str
    latency_seconds: float


class ExtractionAttempt(Closed):
    stage: Literal["extract"]
    number: Annotated[int, Field(ge=1, le=2)]
    timeout_seconds: Annotated[float, Field(gt=0, le=30)]
    outcome: str
    provider: Literal["openai", "anthropic", "scripted"]
    requested_model: str | None
    model_version: str | None
    prompt_version: str | None


class ExtractionResult(Closed):
    schema_version: Literal["extraction-v1"] = "extraction-v1"
    identity: Identity
    fields: tuple[ValidatedField, ...]
    supporting_records: tuple[NormalizedRecord, ...]
    blockers: tuple[str, ...]
    limitations: tuple[str, ...]
    production_eligible: Literal[False] = False
    parser_version: str | None
    normalizer_versions: tuple[str, ...]
    provider_records: tuple[ProviderRecord, ...]
    attempts: tuple[ExtractionAttempt, ...]
    steps: tuple[str, ...]
