"""Aggregate counters only; no provider content crosses this contract."""

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


class UsageCounts(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    call_count: int = Field(ge=0)
    unconfirmed_calls: int = Field(ge=0)
    unknown_usage_calls: int = Field(ge=0)
    input_tokens: int = Field(ge=0)
    output_tokens: int = Field(ge=0)

    @model_validator(mode="after")
    def consistent(self):
        if not self.unconfirmed_calls <= self.unknown_usage_calls <= self.call_count:
            raise ValueError("Invalid usage counts")
        return self


class StageUsage(UsageCounts):
    stage: Literal["extraction", "matching", "explanation"]


class BatchUsage(UsageCounts):
    organization_id: UUID
    batch_id: UUID
    total_tokens: int = Field(ge=0)
    stages: list[StageUsage] = Field(min_length=3, max_length=3)

    @model_validator(mode="after")
    def totals(self):
        if {s.stage for s in self.stages} != {"extraction", "matching", "explanation"}:
            raise ValueError("Invalid stages")
        for key in UsageCounts.model_fields:
            if getattr(self, key) != sum(getattr(s, key) for s in self.stages):
                raise ValueError("Invalid usage total")
        if self.total_tokens != self.input_tokens + self.output_tokens:
            raise ValueError("Invalid token total")
        return self
