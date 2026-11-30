"""Closed observational progress contracts; never business outcome authority."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

Count = Annotated[int, Field(strict=True, ge=0, le=1000000)]
StageId = Literal["readiness", "extraction", "matching", "reconciliation", "outcomes"]
StageState = Literal[
    "queued", "running", "completed", "failed", "unavailable", "blocked"
]


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Stage(Closed):
    stage: StageId
    state: StageState
    unit: Literal["files", "requests", "member_work"]
    total: Count | None
    completed: Count = 0
    running: Count = 0
    failed: Count = 0
    queued: Count = 0

    @model_validator(mode="after")
    def counts(self):
        if (
            self.total is not None
            and self.completed + self.running + self.failed + self.queued != self.total
        ):
            raise ValueError("progress_cohort_mismatch")
        return self


class StageFrame(Closed):
    kind: Literal["progress"] = "progress"
    progress_version: Literal["stage-observation-v1"] = "stage-observation-v1"
    sequence: Annotated[int, Field(strict=True, ge=1, le=1000000)]
    member_id: UUID | None = None
    stage: Literal["extraction", "matching", "reconciliation", "outcomes"]
    state: Literal["running", "completed", "failed"]
    completed: Count
    failed: Count = 0
    total: Annotated[int, Field(strict=True, ge=1, le=1000)]

    @model_validator(mode="after")
    def counts(self):
        if self.completed + self.failed > self.total or (
            self.state == "completed"
            and (self.completed != self.total or self.failed > 0)
        ):
            raise ValueError("invalid_stage_count")
        return self


class StageObservation(Closed):
    progress_version: Literal["stage-observation-v1"] = "stage-observation-v1"
    request_id: UUID
    job_id: UUID
    organization_id: UUID
    case_id: UUID
    envelope_fingerprint: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    attempt_generation: Annotated[int, Field(strict=True, ge=1)]
    sequence: Annotated[int, Field(strict=True, ge=1)]
    last_progress_at: datetime
    stages: Annotated[list[Stage], Field(min_length=1, max_length=4)]

    @model_validator(mode="after")
    def unique(self):
        if len({s.stage for s in self.stages}) != len(self.stages) or any(
            s.stage == "readiness" for s in self.stages
        ):
            raise ValueError("duplicate_or_invalid_stage")
        return self


Observation = StageObservation


class Execution(Closed):
    total: Count
    pending: Count
    running: Count
    failed: Count
    completed: Count
    superseded: Count
    outcome_pending: Count
    accepted: Count
    historical: Count
    invalid: Count
    sync_available: bool
    reason_codes: Annotated[
        list[Annotated[str, Field(max_length=128)]], Field(max_length=16)
    ]


class FileCounts(Closed):
    included: Count
    excluded: Count
    ready: Count
    pending: Count
    failed: Count


class BatchProgress(Closed):
    progress_version: Literal["batch-progress-v1"] = "batch-progress-v1"
    organization_id: UUID
    batch_id: UUID
    submission_id: UUID
    revision: Annotated[int, Field(strict=True, ge=0)]
    observed_at: datetime | None
    last_progress_at: datetime | None
    observation: Literal["available", "unavailable", "stalled"]
    processing: Literal["queued", "running", "completed", "partial_failure", "failed"]
    active_stage: StageId
    stages: Annotated[list[Stage], Field(min_length=5, max_length=5)]
    files: FileCounts
    execution: Execution

    @model_validator(mode="after")
    def identity(self):
        if [s.stage for s in self.stages] != [
            "readiness",
            "extraction",
            "matching",
            "reconciliation",
            "outcomes",
        ]:
            raise ValueError("invalid_stage_inventory")
        if (
            self.execution.pending
            + self.execution.running
            + self.execution.failed
            + self.execution.completed
            != self.execution.total
        ):
            raise ValueError("invalid_execution_totals")
        return self


class ProgressPage(Closed):
    items: Annotated[list[BatchProgress], Field(max_length=20)]
    next_cursor: Annotated[str, Field(max_length=4096)] | None


class RequestProgress(Closed):
    request_id: UUID
    observation: Observation | None


class RequestProgressPage(Closed):
    items: Annotated[list[RequestProgress], Field(max_length=100)]
    next_cursor: Annotated[str, Field(max_length=4096)] | None


class StageV2(Stage):
    blocked: Count = 0

    @model_validator(mode="after")
    def counts(self):
        if self.total is not None and (
            self.completed + self.running + self.failed + self.queued + self.blocked
            != self.total
        ):
            raise ValueError("progress_cohort_mismatch")
        return self


class BatchProgressV2(BatchProgress):
    progress_version: Literal["batch-progress-v2"] = "batch-progress-v2"
    stages: Annotated[list[StageV2], Field(min_length=5, max_length=5)]


class RunOutcomes(Closed):
    summary_version: Literal["accepted-run-outcomes-v1"] = "accepted-run-outcomes-v1"
    organization_id: UUID
    batch_id: UUID
    submission_id: UUID
    observed_at: datetime
    basis: Literal["recorded_run_acceptance"] = "recorded_run_acceptance"
    total: Count
    accepted: Count
    auto_cleared: Count
    review_required: Count
    human_resolved: Count
    unavailable: Count
    historical: Count
    invalid: Count
    superseded: Count

    @model_validator(mode="after")
    def coverage(self):
        if (
            self.auto_cleared
            + self.review_required
            + self.human_resolved
            + self.unavailable
            != self.accepted
        ):
            raise ValueError("invalid_acceptance_coverage")
        if (
            self.accepted + self.historical + self.invalid > self.total
            or self.superseded > self.total
        ):
            raise ValueError("invalid_outcome_cohort")
        return self
