"""Closed standalone explanation contracts; never application authority."""

from typing import Annotated, Literal

from pydantic import Field, model_validator

from src.contracts.business import Closed, Id
from src.contracts.extraction import ProviderRecord
from src.contracts.reconciliation import (
    Check,
    Provenance,
    ReconciliationRequest,
    ReconciliationResult,
)

MAX_BYTES = 64 * 1024 * 1024
MAX_FINDINGS = 10000
MAX_PROVIDER_BYTES = 64 * 1024
MAX_RESPONSE_BYTES = 256 * 1024


class ExplanationRequest(Closed):
    schema_version: Literal["explanation-v1"] = "explanation-v1"
    reconciliation_request: ReconciliationRequest
    reconciliation_result: ReconciliationResult

    @model_validator(mode="after")
    def correlation(self):
        req, res = self.reconciliation_request, self.reconciliation_result
        for key in (
            "organization_id",
            "batch_id",
            "snapshot_id",
            "batch_context_version",
            "business_pack_id",
            "pack_version",
            "rule_version",
        ):
            if getattr(req, key) != getattr(res, key):
                raise ValueError("explanation_identity_mismatch")
        identities = {
            e.matching_request.context.identity.case_id: (
                e.matching_request.context.identity
            )
            for e in req.entries
        }
        if (
            len(res.registry) != len(identities)
            or {e.identity.case_id: e.identity for e in res.registry} != identities
        ):
            raise ValueError("explanation_registry_mismatch")
        return self


class Finding(Closed):
    check: Check
    sentence: str


class Notice(Closed):
    origin: str
    case_id: Id | None
    code: str
    sentence: str


class Selection(Closed):
    finding_ids: Annotated[tuple[Id, ...], Field(max_length=MAX_FINDINGS)]


class ExplanationAttempt(Closed):
    stage: Literal["explain"]
    number: Annotated[int, Field(ge=1, le=2)]
    timeout_seconds: Annotated[float, Field(gt=0, le=30)]
    outcome: str


class ExplanationResult(Closed):
    schema_version: Literal["explanation-v1"] = "explanation-v1"
    graph_version: Literal["explanation-v1"] = "explanation-v1"
    renderer_version: Literal["check-sentences-v1"] = "check-sentences-v1"
    reconciliation: ReconciliationResult
    findings: Annotated[tuple[Finding, ...], Field(max_length=MAX_FINDINGS)]
    notices: Annotated[tuple[Notice, ...], Field(max_length=MAX_FINDINGS)]
    citation_index: tuple[Provenance, ...]
    case_findings: dict[Id, tuple[Id, ...]]
    selected_ids: tuple[Id, ...]
    sentences: tuple[str, ...]
    method: Literal["deterministic", "model_selected", "deterministic_fallback"]
    warnings: tuple[str, ...] = ()
    attempts: tuple[ExplanationAttempt, ...] = ()
    provider_records: tuple[ProviderRecord, ...] = ()
    model_version: str | None = None
    prompt_version: str | None = None
    production_eligible: Literal[False] = False
    steps: tuple[str, ...]
