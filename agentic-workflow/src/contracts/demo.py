"""Explicit v1 contracts for the local workflow smoke test."""

from typing import Annotated, Generic, Literal, TypeVar
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StrictStr, field_validator

Message = Annotated[StrictStr, Field(min_length=1, max_length=1000)]


class DemoRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"]
    request_id: UUID
    message: Message

    @field_validator("message")
    @classmethod
    def nonblank_message(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Message must contain non-whitespace content")
        return value


class DemoResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"]
    request_id: UUID
    workflow_version: Literal["demo-v1"]
    status: Literal["completed"]
    demo: Literal[True]
    normalized_message: Message
    steps: tuple[Literal["normalize_message"], Literal["build_result"]]

    @field_validator("normalized_message")
    @classmethod
    def normalized_content(cls, value: str) -> str:
        if not value or value != " ".join(value.split()):
            raise ValueError("Result message must contain normalized content")
        return value


Code = TypeVar("Code")


class FailureDetail(BaseModel, Generic[Code]):
    model_config = ConfigDict(extra="forbid")
    code: Code
    request_id: UUID


class FailureResponse(BaseModel, Generic[Code]):
    model_config = ConfigDict(extra="forbid")
    error: FailureDetail[Code]


DEMO_RESULT_EXAMPLE = {
    "schema_version": "1.0",
    "request_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
    "workflow_version": "demo-v1",
    "status": "completed",
    "demo": True,
    "normalized_message": "Hello xSyncrAI",
    "steps": ["normalize_message", "build_result"],
}
