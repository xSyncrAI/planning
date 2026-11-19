"""Closed transport contracts for the explicitly limited durable skeleton."""

import hashlib
import json
from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, model_validator

from src.contracts.business import Attempt, BusinessRequest, BusinessResult, Closed, Id

MAX_INPUT = 1024 * 1024
MAX_OUTPUT = 4 * 1024 * 1024
ErrorCode = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,79}$")]


class RunSubmission(Closed):
    transport_version: Literal["durable-skeleton-v1"]
    input: BusinessRequest

    def canonical(self):
        return json.dumps(
            self.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        )

    def fingerprint(self):
        return hashlib.sha256(self.canonical().encode()).hexdigest()


class Observations(Closed):
    complete: bool = False
    attempts: Annotated[tuple[Attempt, ...], Field(max_length=6)] = ()


class Progress(Closed):
    stage: Literal["executing", "validating"]


class AttemptSummary(Closed):
    number: Annotated[int, Field(ge=1, le=3)]
    generation: Annotated[int, Field(ge=1)]
    started_at: datetime
    ended_at: datetime | None
    error_code: ErrorCode | None
    observations: Observations


class Acceptance(Closed):
    transport_version: Literal["durable-skeleton-v1"] = "durable-skeleton-v1"
    request_id: Id
    job_id: Id
    state: Literal["queued", "running", "completed", "failed"]
    status_url: str


class RunStatus(Acceptance):
    organization_id: Id
    case_id: Id
    input_revision: str
    batch_context_version: str
    attempt_count: Annotated[int, Field(ge=0, le=3)]
    attempt_limit: Annotated[int, Field(ge=1, le=3)]
    available_at: datetime
    created_at: datetime
    progress: Progress | None
    attempts: Annotated[tuple[AttemptSummary, ...], Field(max_length=3)]
    result: BusinessResult | None
    terminal_error: ErrorCode | None

    @model_validator(mode="after")
    def state_output(self):
        if (self.state == "completed") != (self.result is not None):
            raise ValueError("Result/state mismatch")
        if (self.state == "failed") != (self.terminal_error is not None):
            raise ValueError("Error/state mismatch")
        return self


class DurableError(Closed):
    code: ErrorCode
    correlation_id: Id


class DurableFailure(Closed):
    error: DurableError


class ChildSuccess(Closed):
    kind: Literal["completed"]
    result: BusinessResult


class ChildFailure(Closed):
    kind: Literal["failed"]
    code: ErrorCode
    retryable: bool
    observations: Observations
