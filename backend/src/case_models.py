"""Bounded public case inspection contracts; unknowns stay explicit."""

from datetime import date, datetime
from typing import Annotated, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, Field

Text = Annotated[str, Field(max_length=4096)]
Token = Annotated[str, Field(max_length=4096)]
Status = Literal[
    "pending",
    "awaiting_review",
    "awaiting_information",
    "auto_cleared",
    "human_resolved",
    "rejected",
    "stale",
]
IssueType = Literal[
    "price",
    "quantity",
    "missing",
    "duplicate",
    "extraction",
    "unsupported",
    "processing",
]


class Public(BaseModel):
    """Whitelist public fields even when database projections grow."""


class State(Public):
    processing: Literal["not_started", "queued", "running", "completed", "failed"]
    analysis_freshness: Literal["current", "stale"] | None
    current_outcome: (
        Literal[
            "pending", "awaiting_review", "auto_cleared", "human_resolved", "rejected"
        ]
        | None
    )
    last_accepted_outcome: (
        Literal["pending", "awaiting_review", "auto_cleared", "human_resolved"] | None
    )
    can_close: bool


class QueueResult(Public):
    projection_version: Literal["queue-result-v1"]
    available: bool
    reason: (
        Literal["no_accepted_analysis", "identity_unavailable", "no_reported_checks"]
        | None
    )
    analysis_id: UUID | None
    current: bool
    categories: list[
        Literal[
            "price",
            "quantity",
            "missing",
            "duplicate",
            "extraction",
            "unsupported",
            "processing",
            "other",
        ]
    ] = Field(max_length=8)
    totals: dict[
        Literal[
            "reported", "passed", "review_needed", "not_evaluated", "human_resolved"
        ],
        str | None,
    ]


class CaseRow(Public):
    id: UUID
    organization_id: UUID
    batch_id: UUID
    source_record_id: UUID
    document_id: UUID
    created_at: datetime
    business_pack_id: Text
    pack_version: Text
    input_revision: str = Field(pattern=r"^[1-9][0-9]*$", max_length=19)
    version: str = Field(pattern=r"^[1-9][0-9]*$", max_length=19)
    state: State
    status: Status
    invoice_number: Text | None
    supplier_id: Text | None
    supplier_name: Text | None
    po_number: Text | None
    invoice_total: Text | None
    currency: Text | None
    discrepancy: Text | None = None
    reconciliation_result: QueueResult | None = None


T = TypeVar("T")


class PageContext(Public):
    input_revision: str
    case_version: str
    accepted_result_id: UUID | None
    analysis_current: bool


class Page(Public, Generic[T]):
    context: PageContext | None = None
    items: list[T] = Field(max_length=100)
    next_cursor: Token | None
    next_url: Token | None


class CaseCollection(Page[CaseRow]):
    total_count: str = Field(pattern=r"^(0|[1-9][0-9]{0,19})$")


class Line(Public):
    id: UUID
    line_id: UUID
    line_number: int | None
    po_line_number: int | None
    item_code: Text | None
    quantity: Text | None
    unit: Text | None
    unit_price: Text | None
    line_amount: Text | None
    classifications_url: Token


class Check(Public):
    id: UUID
    line_id: UUID | None
    shared: bool
    check_type: Text
    execution_state: Literal["not_run", "pending", "processing_failed", "completed"]
    result: Literal["pass", "fail", "unable_to_evaluate", "not_applicable"] | None
    reason_code: Text | None
    issue_category: Literal["business", "input", "unsupported"] | None
    compared_values_url: Token
    citations_url: Token


class Evidence(Public):
    id: UUID
    record_kind: Literal["invoice", "supplier", "po", "receipt", "email"] | None = None
    state: Literal["candidate", "confirmed", "rejected", "source"]
    method: Text | None
    document_id: UUID
    source_record_id: UUID
    content_url: Token
    provenance_url: Token


class ReviewBatch(Public):
    id: UUID
    name: Text
    state: Text
    basis: Literal["selected_batch", "suggested_review_batch"]
    total: str = Field(pattern=r"^[0-9]{1,20}$")
    completed: str = Field(pattern=r"^[0-9]{1,20}$")
    failed: str = Field(pattern=r"^[0-9]{1,20}$")
    review: str = Field(pattern=r"^[0-9]{1,20}$")


class ReviewContext(Public):
    projection_version: Literal["review-context-v1"]
    organization_id: UUID
    observed_at: datetime
    filters: dict[str, str]
    selection_basis: Literal["first_actionable_in_server_order"]
    availability: Literal["available", "no_actionable_matches"]
    candidate: CaseRow | None
    evidence: list[Evidence] = Field(max_length=4)
    more_sources: bool
    batch: ReviewBatch | None


class Event(Public):
    id: UUID
    created_at: datetime
    event_type: Text
    actor_id: UUID | None
    request_id: UUID | None
    decision_id: UUID | None
    decision_kind: Literal["resolve", "reject", "request_more"] | None
    rationale_url: Token | None


class Participation(Public):
    id: UUID
    shared_check_id: UUID
    line_id: UUID
    demand_class: Literal["confirmed", "potential", "unbounded"]
    quantity: Text | None


class Citation(Public):
    id: UUID
    document_id: UUID | None
    field_path: Text
    location_kind: Literal["csv", "pdf", "eml_header", "eml_body", "derived"]
    record_number: int | None
    column_name: Text | None
    page: int | None
    header_name: Text | None
    char_start: int | None
    char_end: int | None
    method: Text
    text_url: Token
    document_provenance_url: Token | None


class Fragment(Public):
    text: str = Field(max_length=4096)
    offset: int = Field(ge=0)
    next_offset: int | None
    next_url: Token | None
    encoding: Literal["text", "json"]


class ExplainedCheck(Public):
    id: UUID
    sentence: str = Field(max_length=4096)
    incomplete: bool
    sentence_url: Token
    citations_url: Token
    check_type: Text
    result: Literal["pass", "fail", "unable_to_evaluate"]
    issue_category: Literal["business", "input", "unsupported", "processing"] | None
    compared: dict[str, str | None]
    scope: Literal["invoice", "line", "field", "reference", "po_line"]


class ExplanationPage(Public):
    organization_id: UUID
    case_id: UUID
    analysis_id: UUID | None
    current: bool
    renderer_version: Literal["check-sentences-v1"] | None
    items: list[ExplainedCheck] = Field(max_length=100)
    next_cursor: Token | None
    next_url: Token | None


class Analysis(Public):
    id: UUID
    request_id: UUID
    disposition: Literal["accepted", "historical", "invalid"]
    model_version: Text | None
    prompt_version: Text | None
    graph_version: Text | None
    current: bool


class Detail(CaseRow):
    extraction_url: Token | None = None
    revision_id: UUID
    invoice_date: date | None
    remit_to_address: Text | None
    tax: Text | None
    shipping: Text | None
    discount: Text | None
    classifications_url: Token
    accepted_analysis: Analysis | None
    lines: Page[Line]
    checks: Page[Check]
    evidence: Page[Evidence]
    history: Page[Event]
    participations_url: Token
    citations_url: Token


class CaseError(Public):
    code: Literal[
        "unauthenticated",
        "forbidden",
        "not_found",
        "version_conflict",
        "invalid_case_query",
        "dependency_unavailable",
    ]
    correlation_id: UUID
    details: list[dict] = Field(max_length=0)


class CaseErrorEnvelope(Public):
    error: CaseError


class MatchingSource(Public):
    document_id: UUID
    source_record_id: UUID
    location: dict[str, str | int | None]
    excerpt: Annotated[str, Field(max_length=512)]
    incomplete: bool
    content_url: Token


class MatchingAdvice(Public):
    relation: Literal["supplier", "po", "po_line"]
    source: Text
    target_id: UUID | None
    disposition: Literal["suggestion", "abstention"]
    hypothesis: Text
    uncertainty: Literal["unconfirmed", "insufficient_evidence"]
    references: list[MatchingSource] = Field(max_length=32)


class MatchingAssistancePage(Public):
    organization_id: UUID
    case_id: UUID
    analysis_id: UUID | None
    current: bool
    state: Literal[
        "disabled", "not_needed", "suggested", "abstained", "unavailable", "failed"
    ]
    failure_code: Text | None
    requested_model: Text | None
    returned_model: Text | None
    prompt_version: Text | None
    tool_version: Text | None
    call_count: Annotated[int, Field(ge=0, le=8)]
    items: list[MatchingAdvice] = Field(max_length=25)
    next_cursor: Token | None
    next_url: Token | None


class PdfFieldCitation(Public):
    region: str = Field(pattern=r"^r[1-9][0-9]{0,5}$")
    page: Literal[1]
    bbox: tuple[float, float, float, float]
    start: int = Field(ge=0)
    end: int = Field(ge=1)
    text_preview: str = Field(max_length=1000)
    text_complete: bool
    text_url: Token
    content_url: Token


class PdfField(Public):
    field_path: str = Field(max_length=80)
    line_id: UUID | None
    original_value: Text | int | None
    value: Text | int | None
    classification: Text
    original_classification: Text
    method: Literal["pending", "unavailable", "openai", "correction"]
    correction_id: UUID | None
    original_raw_preview: str | None = Field(max_length=1000)
    original_raw_complete: bool
    original_raw_url: Token
    citations: list[PdfFieldCitation] = Field(max_length=16)
    citations_complete: bool
    citation_count: int = Field(ge=0, le=2048)


class PdfExtractionMetadata(Public):
    state: Literal[
        "pending",
        "unavailable",
        "completed",
        "transient_failed",
        "permanent_failed",
        "indeterminate",
    ]
    current: bool
    document_id: UUID
    preparation_id: UUID
    extraction_id: UUID | None
    requested_model: Text
    returned_model: Text | None
    prompt_version: Text
    parser_version: Text
    schema_version: Text
    recorded_call_count: int = Field(ge=0, le=2)
    input_tokens: int | None = Field(ge=0, le=24000)
    output_tokens: int | None = Field(ge=0, le=16384)
    failure_code: Text | None
    content_url: Token


class PdfExtractionPage(Page[PdfField]):
    organization_id: UUID
    case_id: UUID
    metadata: PdfExtractionMetadata


Count = Annotated[str, Field(pattern=r"^(0|[1-9][0-9]{0,19})$")]


class CheckOutcome(Public):
    id: UUID
    storage_check_id: UUID
    canonical_check_id: UUID | None
    line_id: UUID | None
    shared: bool
    scope: Literal["invoice", "line", "field", "reference", "po_line"]
    check_type: Text
    execution_state: Literal["not_run", "pending", "processing_failed", "completed"]
    result: Literal["pass", "fail", "unable_to_evaluate", "not_applicable"] | None
    reason_code: Text | None
    issue_category: Literal["business", "input", "unsupported", "processing"] | None
    display_state: Literal[
        "review_needed", "not_evaluated", "human_resolved", "passed", "not_applicable"
    ]
    compared: dict[str, Text | None]
    sentence: Text | None
    incomplete: bool
    sentence_url: Token | None
    citations_url: Token
    decision_id: UUID | None
    receipt_url: Token | None


class CheckTotals(Public):
    reported: Count | None
    applicable: Count | None
    passed: Count | None
    review_needed: Count | None
    not_evaluated: Count | None
    human_resolved: Count | None
    not_applicable: Count | None


class CheckOutcomesPage(Public):
    projection_version: Literal["check-outcomes-v1"]
    organization_id: UUID
    case_id: UUID
    analysis_id: UUID | None
    input_revision: Annotated[str, Field(pattern=r"^[1-9][0-9]{0,18}$")]
    case_version: Annotated[str, Field(pattern=r"^[1-9][0-9]{0,18}$")]
    current: bool
    resolution_observation: Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
    coverage_available: bool
    coverage_reason: (
        Literal["no_accepted_analysis", "identity_unavailable", "no_reported_checks"]
        | None
    )
    totals: CheckTotals
    items: list[CheckOutcome] = Field(max_length=100)
    next_cursor: Token | None
    next_url: Token | None
