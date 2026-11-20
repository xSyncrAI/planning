"""Bounded operational aggregates; evaluation values remain explicitly unmeasured."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, Field

from src.case_models import IssueType

Count = Annotated[str, Field(pattern=r"^(0|[1-9][0-9]*)$", max_length=20)]
Amount = Annotated[str, Field(pattern=r"^-?[0-9]+(\.[0-9]+)?$", max_length=128)]


class Public(BaseModel):
    """Whitelist public fields instead of exposing raw SQL records."""


class Scope(Public):
    organization_id: UUID
    batch_id: UUID | None
    observed_at: datetime
    counting_unit: Literal["invoice_case"] = "invoice_case"


class Processing(Public):
    denominator: Count
    not_started: Count
    queued: Count
    running: Count
    completed: Count
    failed: Count


class Freshness(Public):
    denominator: Count
    never_analyzed: Count
    current: Count
    stale: Count


class Outcomes(Public):
    denominator: Count
    pending: Count
    stale: Count
    awaiting_review: Count
    awaiting_information: Count
    auto_cleared: Count
    human_resolved: Count
    rejected: Count


class Cases(Public):
    total: Count
    processing: Processing
    freshness: Freshness
    outcomes: Outcomes


class BatchStates(Public):
    staging: Count
    ready: Count
    analyzing: Count
    failed: Count


class Batches(Public):
    total: Count
    denominator: Count
    by_state: BatchStates


class Review(Public):
    count: Count
    denominator: Count


class QueueFilter(Public):
    status: Literal["awaiting_review", "awaiting_information"]
    type: IssueType
    batch_id: UUID | None


class AttentionItem(Review):
    type: IssueType
    filters: list[QueueFilter] = Field(min_length=2, max_length=2)


class Attention(Public):
    counting_unit: Literal["case_per_type"] = "case_per_type"
    categories_overlap: Literal[True] = True
    items: list[AttentionItem] = Field(min_length=7, max_length=7)


class CurrencyAmount(Public):
    currency: str = Field(min_length=1, max_length=4096)
    amount: Amount
    included_case_count: Count


class ReviewAmount(Public):
    basis: Literal["invoice_total"] = "invoice_total"
    eligible_case_count: Count
    included_case_count: Count
    excluded_case_count: Count
    missing_amount_count: Count
    missing_currency_count: Count
    currencies: list[CurrencyAmount] = Field(max_length=100)


class Summary(Public):
    scope: Scope
    batches: Batches
    cases: Cases
    review_required: Review
    attention: Attention
    amount_under_review: ReviewAmount


MetricId = Literal[
    "unsafe_auto_clear_rate",
    "unsafe_review_required_rate",
    "exception_precision",
    "exception_recall",
    "extraction_value_correctness",
    "evidence_traceability",
    "structured_output_validity",
    "latency",
    "retries",
    "failure_isolation",
]
MetricUnit = Literal[
    "case_ratio_among_auto_clears",
    "case_ratio_among_ground_truth_review_required",
    "issue_classification_ratio",
    "field_ratio",
    "field_claim_support_ratio",
    "execution_ratio",
    "milliseconds_per_execution",
    "attempt_count",
]


class Unavailable(Public):
    availability: Literal["unavailable"] = "unavailable"
    reason: Literal["no_published_evaluation"] = "no_published_evaluation"


class Metric(Unavailable):
    id: MetricId
    unit: MetricUnit
    value: None = None
    numerator: None = None
    denominator: None = None


class Evaluation(Unavailable):
    scope: Scope
    dataset_version: None = None
    evaluation_run_id: None = None
    path: None = None
    stage: None = None
    metrics: list[Metric] = Field(min_length=10, max_length=10)


class SummaryError(Public):
    code: Literal[
        "unauthenticated",
        "forbidden",
        "not_found",
        "invalid_summary_query",
        "dependency_unavailable",
    ]
    correlation_id: UUID
    details: list[dict] = Field(max_length=0)


class SummaryErrorEnvelope(Public):
    error: SummaryError
