"""Bounded public history contracts; exact structured values use fragments."""

from datetime import datetime
from typing import Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.analysis_models import Configuration
from src.correction_models import Revision


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RevisionEntry(Closed):
    id: UUID
    revision: Revision
    created_at: datetime
    actor_id: UUID | None
    current_input: bool
    membership_quality: Literal["current", "legacy_current", "unknown"]
    detail_url: str = Field(max_length=4096)
    lines_url: str = Field(max_length=4096)
    evidence_url: str = Field(max_length=4096)


Availability = Literal["available", "not_produced", "unsupported", "invalid"]


class RunEntry(Closed):
    id: UUID
    submission_id: UUID | None
    case_revision_id: UUID
    input_revision: Revision
    context_generation: Revision
    snapshot_id: UUID
    snapshot_analysis_id: UUID
    expected_case_version: Revision
    configuration: Configuration
    created_at: datetime
    processing: Literal["pending", "running", "failed", "completed"]
    disposition: (
        Literal["stored_unpromoted", "historical", "accepted", "invalid"] | None
    )
    last_error: str | None = Field(max_length=80)
    active: bool
    accepted: bool
    analysis_current: bool
    result_id: UUID | None
    availability: Availability
    detail_url: str = Field(max_length=4096)


class HistoryContext(Closed):
    organization_id: UUID
    case_id: UUID
    case_version: Revision
    current_accepted_result_id: UUID | None
    current_analysis_fresh: bool
    request_id: UUID | None = None
    result_id: UUID | None = None
    selected_run_is_accepted: bool = False
    availability: Availability = "available"
    acceptance_applicability: Literal["recorded", "unknown", "not_accepted"] = "unknown"


T = TypeVar("T")


class HistoryPage(Closed, Generic[T]):
    context: HistoryContext
    items: list[T] = Field(max_length=100)
    next_cursor: str | None = Field(max_length=4096)
    next_url: str | None = Field(max_length=4096)


class HistoryItem(Closed):
    id: UUID
    kind: str = Field(max_length=40)
    label: str = Field(max_length=256)
    value_preview: str = Field(max_length=1024)
    incomplete: bool
    value_url: str = Field(max_length=4096)
    check_type: str | None = Field(default=None, max_length=256)
    execution_state: str | None = Field(default=None, max_length=40)
    result: str | None = Field(default=None, max_length=40)
    decision_id: UUID | None = None
    receipt_url: str | None = Field(default=None, max_length=4096)
    at_acceptance: bool | None = None
    currently_applicable: bool | None = None
    acceptance_reason: str | None = Field(default=None, max_length=80)
    current_reason: str | None = Field(default=None, max_length=80)


class RunDetail(Closed):
    context: HistoryContext
    run: RunEntry
    inputs_url: str = Field(max_length=4096)
    checks_url: str = Field(max_length=4096)
    explanation_url: str = Field(max_length=4096)
    citations_url: str = Field(max_length=4096)
    participations_url: str = Field(max_length=4096)
    decisions_url: str = Field(max_length=4096)
    corrections_url: str = Field(max_length=4096)
    decision_receipts_url: str = Field(max_length=4096)
    versions_url: str | None = Field(max_length=4096)


class HistoryFragment(Closed):
    context: HistoryContext
    text: str = Field(max_length=4096)
    offset: int = Field(ge=0)
    next_offset: int | None = Field(ge=0)
    next_url: str | None = Field(max_length=4096)
    encoding: Literal["json"] = "json"
