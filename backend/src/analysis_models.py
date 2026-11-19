"""Closed public metadata contracts for immutable owner analysis requests."""

from datetime import datetime
from typing import Annotated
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


class RequestPage(Closed):
    items: list[RequestMetadata] = Field(max_length=100)
    next_cursor: str | None = Field(max_length=4096)


class AnalysisError(Closed):
    code: str = Field(max_length=64)
    correlation_id: UUID
    details: list[dict] = Field(max_length=0)


class AnalysisErrorEnvelope(Closed):
    error: AnalysisError
