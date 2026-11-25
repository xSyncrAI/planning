"""Bounded owner decision commands and immutable commit receipts."""

import hashlib
import json
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from src.case_models import State
from src.correction_models import Closed, Revision, unique_object

BODY_LIMIT = 64 * 1024
Kind = Literal["resolve", "reject", "request_more"]


class DecisionScope(Closed):
    issue_id: UUID
    observation_id: UUID


class DecisionCommand(Closed):
    kind: Kind
    expected_case_version: Revision
    idempotency_key: Annotated[
        str, Field(min_length=1, max_length=128, pattern=r"^[!-~]+$")
    ]
    rationale: Annotated[str, Field(min_length=12, max_length=4096)]
    authority_basis: Annotated[str, Field(min_length=1, max_length=4096)]
    scopes: Annotated[list[DecisionScope], Field(max_length=100)]
    provenance_ids: Annotated[list[UUID], Field(max_length=32)] = Field(
        default_factory=list
    )

    @model_validator(mode="after")
    def valid(self):
        if int(self.expected_case_version) > 9223372036854775807:
            raise ValueError("invalid_version")
        for name, minimum in (("rationale", 12), ("authority_basis", 1)):
            value = getattr(self, name).strip()
            if len(value) < minimum or "\x00" in value:
                raise ValueError("invalid_" + name)
            setattr(self, name, value)
        if self.kind == "resolve" and not self.scopes:
            raise ValueError("missing_scope")
        if self.kind == "reject" and self.scopes:
            raise ValueError("rejection_is_case_wide")
        if len({s.issue_id for s in self.scopes}) != len(self.scopes):
            raise ValueError("duplicate_issue")
        if len(set(self.provenance_ids)) != len(self.provenance_ids):
            raise ValueError("duplicate_evidence")
        return self

    def canonical(self):
        value = self.model_dump(mode="json")
        value["scopes"] = sorted(value["scopes"], key=lambda s: s["issue_id"])
        value["provenance_ids"].sort()
        return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)

    def fingerprint(self):
        return hashlib.sha256(self.canonical().encode()).hexdigest()


class DecisionReceipt(Closed):
    decision_id: UUID
    case_id: UUID
    actor_id: UUID
    kind: Kind
    rationale: Annotated[str, Field(max_length=4096)]
    authority_basis: Annotated[str, Field(max_length=4096)]
    scopes: Annotated[list[DecisionScope], Field(max_length=100)]
    provenance_ids: Annotated[list[UUID], Field(max_length=32)]
    created_at: datetime
    expected_case_version: Revision
    resulting_case_version: Revision
    committed_state: State


class DecisionIssue(Closed):
    issue_id: UUID
    observation_id: UUID
    check_type: Annotated[str, Field(max_length=256)]
    category: Literal["business", "input", "unsupported"]
    eligible: bool
    resolved: bool
    blocked_reason: Annotated[str, Field(max_length=256)] | None


class DecisionContext(Closed):
    case_id: UUID
    case_version: Revision
    input_revision: Revision
    batch_context_generation: Revision
    accepted_result_id: UUID | None
    analysis_freshness: Literal["current", "stale"] | None
    can_resolve: bool
    can_reject: bool
    can_request_more: bool
    blocker_count: int = Field(ge=0)
    items: Annotated[list[DecisionIssue], Field(max_length=100)]
    next_cursor: Annotated[str, Field(max_length=4096)] | None


class LegacyDecision(Closed):
    decision_id: UUID
    case_id: UUID
    actor_id: UUID
    kind: Kind
    created_at: datetime
    expected_case_version: Revision
    receipt_available: Literal[False] = False
    rationale_url: Annotated[str, Field(max_length=4096)]


class DecisionPage(Closed):
    items: Annotated[list[DecisionReceipt | LegacyDecision], Field(max_length=100)]
    next_cursor: Annotated[str, Field(max_length=4096)] | None


def parse_command(body: bytes):
    if len(body) > BODY_LIMIT:
        raise ValueError("body_limit")
    value = json.loads(body, object_pairs_hook=unique_object)
    return DecisionCommand.model_validate_json(json.dumps(value, allow_nan=False))
