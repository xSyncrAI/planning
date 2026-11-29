"""Closed public metadata contracts for immutable owner analysis requests."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from src.correction_models import Revision


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Configuration(Closed):
    business_pack_id: Annotated[str, Field(min_length=1, max_length=256)]
    pack_version: Annotated[str, Field(min_length=1, max_length=256)]
    rule_set_id: UUID
    schema_version: Annotated[str, Field(min_length=1, max_length=256)]
    evaluator_version: Annotated[str, Field(min_length=1, max_length=256)]
    definition_fingerprint: Annotated[str, Field(pattern="^[0-9a-f]{64}$")]


class Command(Configuration):
    expected_context_generation: Revision
    expected_case_version: Revision | None = None


class Receipt(Closed):
    id: UUID
    batch_id: UUID
    case_id: UUID | None
    context_generation: Revision
    created_at: datetime
    request_count: int = Field(ge=1, le=1000)
    requests_url: str = Field(max_length=4096)


class Readiness(Closed):
    allowed: bool
    owner_eligible: bool
    reason_codes: list[str] = Field(max_length=16)
    invoice_count: int = Field(ge=0)
    invoice_limit: int | None = Field(default=None, ge=1, le=1000)
    line_count: int | None = Field(default=None, ge=0)
    line_limit: int | None = Field(default=None, ge=1, le=10000)
    expected_context_generation: Revision
    expected_case_version: Revision | None = None
    configuration: Configuration | None
    submission: Receipt | None
    blockers_url: str | None = Field(default=None, max_length=4096)


class RequestMetadata(Closed):
    id: UUID
    case_id: UUID
    batch_id: UUID
    case_revision_id: UUID
    snapshot_analysis_id: UUID
    expected_case_version: Revision
    schema_version: str = Field(max_length=256)
    business_pack_id: str = Field(max_length=256)
    pack_version: str = Field(max_length=256)
    created_at: datetime
    snapshot_id: UUID
    input_revision: Revision
    context_generation: Revision
    configuration: Configuration

    matching_mode: Literal["deterministic", "openai"] | None = None
    matching_model: Annotated[str, Field(max_length=128)] | None = None


class RequestPage(Closed):
    items: list[RequestMetadata] = Field(max_length=100)
    next_cursor: str | None = Field(max_length=4096)


class AnalysisError(Closed):
    code: str = Field(max_length=64)
    correlation_id: UUID
    details: list[dict] = Field(max_length=0)


class AnalysisErrorEnvelope(Closed):
    error: AnalysisError


class ExecutionCounts(Closed):
    total: int = Field(ge=0, le=1000)
    pending: int = Field(ge=0, le=1000)
    running: int = Field(ge=0, le=1000)
    failed: int = Field(ge=0, le=1000)
    completed: int = Field(ge=0, le=1000)
    superseded: int = Field(ge=0, le=1000)
    outcome_pending: int = Field(ge=0, le=1000)
    accepted: int = Field(default=0, ge=0, le=1000)
    historical: int = Field(default=0, ge=0, le=1000)
    invalid: int = Field(default=0, ge=0, le=1000)
    sync_available: bool
    reason_codes: list[str] = Field(default_factory=list, max_length=16)


class ExecutionRequest(RequestMetadata):
    processing: Literal["pending", "running", "failed", "completed"] = "pending"
    last_error: str | None = Field(default=None, max_length=80)
    disposition: (
        Literal["stored_unpromoted", "historical", "accepted", "invalid"] | None
    ) = None
    observed_at: datetime | None = None
    active: bool = True


class ExecutionPage(Closed):
    items: list[ExecutionRequest] = Field(max_length=100)
    next_cursor: str | None = Field(max_length=4096)
