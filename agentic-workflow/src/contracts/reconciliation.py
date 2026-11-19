"""Closed standalone batch reconciliation contracts, without production authority."""

from datetime import datetime
from typing import Annotated, Literal

from pydantic import Field, model_validator

from src.contracts.business import Closed, Id, Revision
from src.contracts.extraction import Citation, ExtractionResult, Identity
from src.contracts.matching import MatchingRequest, MatchingResult

MAX_BYTES = 64 * 1024 * 1024


class Rejection(Closed):
    disposition_id: Id
    actor_id: Id
    authority_reference: Annotated[
        str, Field(min_length=1, max_length=256, pattern=r"^\S+$")
    ]
    recorded_at: str
    rationale: Annotated[str, Field(min_length=1, max_length=4096)]

    @model_validator(mode="after")
    def timestamp(self):
        if datetime.fromisoformat(self.recorded_at).tzinfo is None:
            raise ValueError("invalid_rejection_timestamp")
        return self


class Entry(Closed):
    matching_request: MatchingRequest
    matching_result: MatchingResult
    rejection: Rejection | None = None


class ReconciliationRequest(Closed):
    schema_version: Literal["reconciliation-v1"] = "reconciliation-v1"
    business_pack_id: Literal["procure_to_pay"] = "procure_to_pay"
    pack_version: Literal["fixture-v0.1"] = "fixture-v0.1"
    rule_version: Literal["fixture-v0.1-zero-v1"] = "fixture-v0.1-zero-v1"
    organization_id: Id
    batch_id: Id
    snapshot_id: Id
    batch_context_version: Revision
    registry_complete: bool
    entries: Annotated[tuple[Entry, ...], Field(min_length=1, max_length=100)]

    @model_validator(mode="after")
    def membership(self):
        cases, invoices = set(), set()
        canonical = None
        documents = records = lines = edges = references = 0
        for entry in self.entries:
            req = entry.matching_request
            identity = req.context.identity
            if (
                (
                    identity.organization_id,
                    req.context.batch_id,
                    identity.snapshot_id,
                    identity.batch_context_version,
                )
                != (
                    self.organization_id,
                    self.batch_id,
                    self.snapshot_id,
                    self.batch_context_version,
                )
                or entry.matching_result.identity != identity
                or entry.matching_result.batch_id != self.batch_id
            ):
                raise ValueError("batch_identity_mismatch")
            invoice = (
                req.extraction_request.invoice_document_id,
                req.extraction_request.invoice_group,
            )
            if identity.case_id in cases or invoice in invoices:
                raise ValueError("duplicate_registry_member")
            cases.add(identity.case_id)
            invoices.add(invoice)
            docs = req.extraction_request.documents
            refdocs = sorted(
                (
                    d.model_dump_json()
                    for d in docs
                    if any(r.kind in {"supplier", "po", "receipt"} for r in d.records)
                )
            )
            context = (
                refdocs,
                sorted(b.model_dump_json() for b in req.bindings),
                req.context.suppliers,
                req.context.purchase_orders,
                req.context.receipts,
            )
            if canonical is not None and context != canonical:
                raise ValueError("conflicting_reference_snapshot")
            canonical = context
            documents += len(docs)
            records += sum(len(d.records) for d in docs)
            references += len(req.bindings)
            lines += len(
                {
                    f.field_path.rsplit(".", 1)[0]
                    for f in req.extraction_result.fields
                    if f.field_path.startswith(("records.", "lines."))
                }
            )
            edges += sum(len(c.candidate_ids) for c in entry.matching_result.candidates)
        if (
            documents > 256
            or records > 1000
            or references > 1000
            or lines > 1000
            or edges > 5000
        ):
            raise ValueError("aggregate_limit")
        return self


class Participant(Closed):
    case_id: Id
    line: str | None = None
    role: Literal["invoice", "confirmed", "potential", "unbounded"] = "invoice"


class Provenance(Closed):
    id: str
    kind: Literal["source", "correction", "confirmation", "context", "derived"]
    citation: Citation | None = None
    authority_id: Id | None = None
    parents: tuple[str, ...] = ()
    value: str | None = None


class Check(Closed):
    id: Id
    check_type: str
    scope: Literal["invoice", "line", "field", "reference", "po_line"]
    subject: str
    participants: tuple[Participant, ...]
    execution_state: Literal["completed"] = "completed"
    result: Literal["pass", "fail", "unable_to_evaluate"]
    issue_category: Literal["business", "input", "unsupported"] | None = None
    failure_code: str | None = None
    codes: tuple[str, ...] = ()
    compared: dict[str, str | None] = {}
    tolerance: Literal["0"] = "0"
    applicability: str
    references: tuple[str, ...]
    rule_version: Literal["fixture-v0.1-zero-v1"] = "fixture-v0.1-zero-v1"


class RegistryObservation(Closed):
    identity: Identity
    rejection: Rejection | None
    extraction: ExtractionResult
    matching: MatchingResult


class ReconciliationResult(Closed):
    schema_version: Literal["reconciliation-v1"] = "reconciliation-v1"
    graph_version: Literal["reconciliation-v1"] = "reconciliation-v1"
    business_pack_id: Literal["procure_to_pay"] = "procure_to_pay"
    pack_version: Literal["fixture-v0.1"] = "fixture-v0.1"
    rule_version: Literal["fixture-v0.1-zero-v1"] = "fixture-v0.1-zero-v1"
    organization_id: Id
    batch_id: Id
    snapshot_id: Id
    batch_context_version: Revision
    registry: tuple[RegistryObservation, ...]
    checks: tuple[Check, ...]
    provenance: tuple[Provenance, ...]
    blockers: tuple[str, ...]
    production_eligible: Literal[False] = False
    attempts: tuple[()] = ()
    model_version: None = None
    prompt_version: None = None
    steps: tuple[str, ...]
