"""Additive large-CSV orchestration boundary; not a legacy capacity override.

These types do not advertise a running executor or confer business authority.
All stage receipts require semantic replay before import.
"""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, PrivateAttr, model_validator

from src.contracts.business_transport import (
    MAX_INPUT,
    MAX_OUTPUT,
    BusinessContext,
    BusinessDocument,
    Closed,
    Code,
    Fingerprint,
    Revision,
    canonical,
    fingerprint,
    runtime_only,
)
from src.contracts.business_v2 import FrozenRejectionV2
from src.contracts.business_v3 import (
    BusinessApplicationRequestV3,
    BusinessConfigurationV3,
)

MAX_INVOICES = 100
MAX_LINES = 1000
MAX_CHILD_CASES = 3
MAX_REFERENCES = {"supplier": 10, "po": 100, "receipt": 100}
MAX_SOURCE_BYTES = 10_000_000
MAX_RECEIPT_BYTES = 32 * 1024 * 1024


class CsvDocument(BusinessDocument):
    profile: Literal["csv"]


class BatchSnapshot(Closed):
    transport_version: Literal["durable-csv-batch-v1"] = "durable-csv-batch-v1"
    snapshot_id: UUID
    organization_id: UUID
    batch_id: UUID
    context_generation: Revision
    configuration: BusinessConfigurationV3
    requests: Annotated[
        list[BusinessApplicationRequestV3], Field(min_length=1, max_length=MAX_INVOICES)
    ]
    context: BusinessContext
    documents: Annotated[list[CsvDocument], Field(min_length=4, max_length=4)]
    corrections: Annotated[list[dict], Field(max_length=1000)]
    line_sources: Annotated[list[dict[str, str]], Field(max_length=MAX_LINES)]

    @model_validator(mode="after")
    def membership(self):
        data = self.model_dump(mode="json")
        runtime_only(data)
        if self.context_generation != self.context.context_generation:
            raise ValueError("context_revision_mismatch")
        if len(canonical(data).encode()) > MAX_INPUT:
            raise ValueError("large_csv_input_capacity")
        documents = {str(d.document_id): d for d in self.documents}
        if len(documents) != len(self.documents):
            raise ValueError("duplicate_document")
        if sum(len(d.content.encode()) for d in self.documents) > MAX_SOURCE_BYTES:
            raise ValueError("large_csv_source_capacity")
        evidence = self.context.completeness.get("evidence", [])
        included = self.context.completeness.get("included_document_ids", [])
        if (
            len(evidence) != 4
            or len(included) != 4
            or set(included) != set(documents)
            or len({e.get("document_id") for e in evidence}) != 4
        ):
            raise ValueError("document_membership")
        for item in evidence:
            document = documents.get(item.get("document_id"))
            if document is None or any(
                str(getattr(document, name)) != str(item.get(name))
                for name in ("occurrence_id", "content_hash", "normalization_id")
            ):
                raise ValueError("evidence_version_mismatch")
        records, counts, kinds = {}, {}, []
        for document in self.documents:
            document_kinds = {r.get("record_kind") for r in document.source_records}
            if len(document_kinds) != 1:
                raise ValueError("large_csv_document_kind")
            kind = next(iter(document_kinds))
            if kind not in {"invoice", *MAX_REFERENCES}:
                raise ValueError("large_csv_document_kind")
            kinds.append(kind)
            for record in document.source_records:
                key = record.get("id")
                if key in records:
                    raise ValueError("duplicate_source_record")
                records[key] = record
            # Reference capacities describe rows, not grouped logical records.
            counts[kind] = counts.get(kind, 0) + len(document.source_rows)
        if set(kinds) != {"invoice", *MAX_REFERENCES}:
            raise ValueError("large_csv_document_kind")
        if any(counts[kind] > cap for kind, cap in MAX_REFERENCES.items()):
            raise ValueError("large_csv_reference_capacity")
        if counts["invoice"] > MAX_LINES:
            raise ValueError("large_csv_line_capacity")
        registry = self.context.registry
        cases = {member.get("case_id") for member in registry}
        sources = {member.get("source_record_id") for member in registry}
        if len(cases) != len(registry) or len(sources) != len(registry):
            raise ValueError("duplicate_registry_member")
        invoice_records = {
            key for key, record in records.items() if record["record_kind"] == "invoice"
        }
        if sources != invoice_records:
            raise ValueError("incomplete_invoice_registry")
        targets = {str(request.case_id): request for request in self.requests}
        if set(targets) != cases or len(targets) != len(self.requests):
            raise ValueError("incomplete_target_requests")
        context_hash = fingerprint(self.context)
        for member in registry:
            request = targets[member["case_id"]]
            if (
                request.organization_id != self.organization_id
                or request.batch_id != self.batch_id
                or request.snapshot_id != self.snapshot_id
                or request.context_generation != self.context_generation
                or request.context_fingerprint != context_hash
                or request.configuration != self.configuration
                or request.case_input != member
                or str(request.case_revision_id) != member.get("revision_id")
                or request.input_revision != member.get("input_revision")
                or fingerprint(request.rule_definition)
                != self.configuration.definition_fingerprint
            ):
                raise ValueError("target_request_identity_mismatch")
        lines = []
        for member in registry:
            UUID(member["case_id"])
            UUID(member["revision_id"])
            if (
                not member.get("input_revision", "").isdecimal()
                or int(member["input_revision"]) < 1
            ):
                raise ValueError("input_revision_mismatch")
            lines.extend(line["line_id"] for line in member.get("lines", []))
            if member.get("rejected_at") is not None:
                rejection = FrozenRejectionV2.model_validate_json(
                    canonical(member.get("rejection"))
                )
                from datetime import datetime

                rejected = datetime.fromisoformat(member["rejected_at"])
                if rejected.tzinfo is None or rejection.recorded_at > rejected:
                    raise ValueError("invalid_rejection_timestamp")
            elif member.get("rejection") is not None:
                raise ValueError("unexpected_rejection_authority")
        if len(lines) > MAX_LINES or len(set(lines)) != len(lines):
            raise ValueError("large_csv_line_capacity")
        if any(source.get("case_id") not in cases for source in self.line_sources):
            raise ValueError("foreign_line_source")
        return self


class MatchingTask(Closed):
    schema_version: Literal["large-csv-matching-task-v1"] = "large-csv-matching-task-v1"
    task_id: UUID
    organization_id: UUID
    batch_id: UUID
    snapshot_id: UUID
    snapshot_fingerprint: Fingerprint
    case_ids: Annotated[list[UUID], Field(min_length=1, max_length=MAX_CHILD_CASES)]

    @model_validator(mode="after")
    def unique_cases(self):
        if len(set(self.case_ids)) != len(self.case_ids):
            raise ValueError("duplicate_task_case")
        return self

    def verify_snapshot(self, snapshot: BatchSnapshot, *, digest=None):
        if (
            len(self.case_ids) > snapshot.configuration.matching.limits.registry_cases
            or self.organization_id != snapshot.organization_id
            or self.batch_id != snapshot.batch_id
            or self.snapshot_id != snapshot.snapshot_id
            or self.snapshot_fingerprint
            != (fingerprint(snapshot) if digest is None else digest)
            or not {str(c) for c in self.case_ids}.issubset(
                member["case_id"] for member in snapshot.context.registry
            )
        ):
            raise ValueError("task_snapshot_mismatch")


class CaseObservation(Closed):
    case_id: UUID
    state: Literal["completed", "failed"]
    # Exact JSON preserves stage serialization order for replay context hashes.
    request_json: Annotated[str, Field(max_length=16 * 1024 * 1024)] | None
    result_json: Annotated[str, Field(max_length=16 * 1024 * 1024)] | None
    error_code: Code | None

    @model_validator(mode="after")
    def terminal(self):
        import json

        completed = self.state == "completed"
        if completed != (self.error_code is None) or completed != (
            self.request_json is not None and self.result_json is not None
        ):
            raise ValueError("observation_state_mismatch")
        if not completed and (
            self.request_json is not None or self.result_json is not None
        ):
            raise ValueError("failed_observation_has_result")
        for value in (self.request_json, self.result_json):
            if value is not None:
                if len(value.encode()) > 16 * 1024 * 1024:
                    raise ValueError("observation_capacity")
                runtime_only(json.loads(value))
        return self


class MatchingReceipt(Closed):
    schema_version: Literal["large-csv-matching-receipt-v1"] = (
        "large-csv-matching-receipt-v1"
    )
    task: MatchingTask
    observations: Annotated[
        list[CaseObservation], Field(min_length=1, max_length=MAX_CHILD_CASES)
    ]

    @model_validator(mode="after")
    def complete(self):
        if len({o.case_id for o in self.observations}) != len(self.observations) or {
            o.case_id for o in self.observations
        } != set(self.task.case_ids):
            raise ValueError("incomplete_task_receipt")
        if len(canonical(self).encode()) > MAX_RECEIPT_BYTES:
            raise ValueError("receipt_capacity")
        return self


class BatchResult(Closed):
    transport_version: Literal["durable-csv-batch-result-v1"] = (
        "durable-csv-batch-result-v1"
    )
    organization_id: UUID
    batch_id: UUID
    snapshot_id: UUID
    snapshot_fingerprint: Fingerprint
    receipt_fingerprints: Annotated[
        list[Fingerprint], Field(min_length=1, max_length=100)
    ]
    case_results: Annotated[
        list[CaseObservation], Field(min_length=1, max_length=MAX_INVOICES)
    ]
    production_eligible: Literal[False] = False

    @model_validator(mode="after")
    def unique(self):
        if len({r.case_id for r in self.case_results}) != len(self.case_results):
            raise ValueError("duplicate_result_case")
        if len(set(self.receipt_fingerprints)) != len(self.receipt_fingerprints):
            raise ValueError("duplicate_result_receipt")
        if len(canonical(self).encode()) > MAX_OUTPUT:
            raise ValueError("large_csv_output_capacity")
        return self

    def verify_membership(
        self, snapshot: BatchSnapshot, receipts: list[MatchingReceipt]
    ):
        """Check full membership; semantic result replay remains mandatory."""
        cases = {UUID(member["case_id"]) for member in snapshot.context.registry}
        actual_receipts = [fingerprint(receipt) for receipt in receipts]
        digest = fingerprint(snapshot)
        if (
            self.organization_id != snapshot.organization_id
            or self.batch_id != snapshot.batch_id
            or self.snapshot_id != snapshot.snapshot_id
            or self.snapshot_fingerprint != digest
            or set(self.receipt_fingerprints) != set(actual_receipts)
            or len(actual_receipts) != len(self.receipt_fingerprints)
            or {result.case_id for result in self.case_results} != cases
        ):
            raise ValueError("batch_result_membership")
        observed = []
        for receipt in receipts:
            receipt.task.verify_snapshot(snapshot, digest=digest)
            observed.extend(observation.case_id for observation in receipt.observations)
        if len(observed) != len(cases) or set(observed) != cases:
            raise ValueError("batch_receipt_membership")


class BatchCapability(Closed):
    transport_version: Literal["durable-csv-batch-v1"] = "durable-csv-batch-v1"
    available: bool = False
    max_invoices: Literal[100] = MAX_INVOICES
    max_invoice_lines: Literal[1000] = MAX_LINES
    max_child_cases: Literal[3] = MAX_CHILD_CASES
    max_documents: Literal[4] = 4
    max_suppliers: Literal[10] = 10
    max_po_lines: Literal[100] = 100
    max_receipt_lines: Literal[100] = 100
    max_input_bytes: Literal[16777216] = MAX_INPUT
    max_output_bytes: Literal[33554432] = MAX_OUTPUT


class BatchOutcome(Closed):
    """Final global result with immutable stage membership, not clearance authority."""

    transport_version: Literal["durable-csv-batch-outcome-v1"] = (
        "durable-csv-batch-outcome-v1"
    )
    organization_id: UUID
    batch_id: UUID
    snapshot_id: UUID
    snapshot_fingerprint: Fingerprint
    receipt_fingerprints: Annotated[
        list[Fingerprint], Field(min_length=1, max_length=100)
    ]
    case_ids: Annotated[list[UUID], Field(min_length=1, max_length=100)]
    result_json: Annotated[str, Field(max_length=MAX_OUTPUT)]
    provider_attempts: Annotated[int, Field(ge=0, le=24)]

    @model_validator(mode="after")
    def scope(self):
        import json

        value = json.loads(self.result_json)
        if not isinstance(value, dict):
            raise ValueError("csv_outcome_schema")
        runtime_only(value)
        if (
            value.get("schema_version") != "csv-reconciliation-result-v2"
            or value.get("organization_id") != str(self.organization_id)
            or value.get("batch_id") != str(self.batch_id)
            or value.get("snapshot_id") != str(self.snapshot_id)
            or set(value.get("case_ids", [])) != {str(c) for c in self.case_ids}
            or len(value.get("case_ids", [])) != len(self.case_ids)
            or len(set(self.case_ids)) != len(self.case_ids)
            or len(set(self.receipt_fingerprints)) != len(self.receipt_fingerprints)
        ):
            raise ValueError("csv_outcome_identity")
        if len(canonical(self).encode()) > MAX_OUTPUT:
            raise ValueError("csv_outcome_capacity")
        return self

    def verify_membership(self, snapshot, receipts):
        digest = fingerprint(snapshot)
        if (
            self.organization_id != snapshot.organization_id
            or self.batch_id != snapshot.batch_id
            or self.snapshot_id != snapshot.snapshot_id
            or self.snapshot_fingerprint != digest
            or {str(c) for c in self.case_ids}
            != {m["case_id"] for m in snapshot.context.registry}
            or set(self.receipt_fingerprints) != {fingerprint(r) for r in receipts}
            or len(self.receipt_fingerprints) != len(receipts)
        ):
            raise ValueError("csv_outcome_membership")
        cases = []
        for receipt in receipts:
            receipt.task.verify_snapshot(snapshot, digest=digest)
            cases.extend(str(c) for c in receipt.task.case_ids)
        if len(cases) != len(self.case_ids) or set(cases) != {
            str(c) for c in self.case_ids
        }:
            raise ValueError("csv_outcome_membership")


class CsvTaskSummary(Closed):
    id: UUID
    state: Literal["queued", "running", "completed", "failed"]
    case_ids: Annotated[list[UUID], Field(min_length=1, max_length=3)]
    attempt_count: Annotated[int, Field(ge=0, le=3)]
    terminal_error: Code | None


class CsvReconciliationSummary(Closed):
    state: Literal["queued", "running", "completed", "failed"]
    attempt_count: Annotated[int, Field(ge=0, le=3)]
    terminal_error: Code | None


class CsvBatchSummary(Closed):
    id: UUID
    snapshot_fingerprint: Fingerprint
    tasks: Annotated[list[CsvTaskSummary], Field(min_length=1, max_length=100)]
    reconciliation: CsvReconciliationSummary | None


class CsvBatchAcceptance(Closed):
    id: UUID
    snapshot_fingerprint: Fingerprint


class CsvOutcomeStatus(Closed):
    state: Literal["queued", "running", "completed", "failed"]
    result: BatchOutcome | None
    terminal_error: Code | None
    attempt_count: Annotated[int, Field(ge=0, le=3)]

    @model_validator(mode="after")
    def terminal(self):
        if (self.state == "completed") != (self.result is not None) or (
            self.state == "failed"
        ) != (self.terminal_error is not None):
            raise ValueError("csv_outcome_state_mismatch")
        return self


class CsvCaseEnvelope(Closed):
    """Small immutable per-case reference to the separately retained parent."""

    transport_version: Literal["durable-csv-case-v1"] = "durable-csv-case-v1"
    parent_fingerprint: Fingerprint
    request_id: UUID
    _parent: BatchSnapshot | None = PrivateAttr(default=None)

    def bind(self, parent):
        if (
            fingerprint(parent) != self.parent_fingerprint
            or sum(r.request_id == self.request_id for r in parent.requests) != 1
        ):
            raise ValueError("csv_case_parent_mismatch")
        self._parent = parent
        return self

    @property
    def parent(self):
        if self._parent is None:
            raise ValueError("csv_case_parent_required")
        return self._parent

    @property
    def request(self):
        return next(r for r in self.parent.requests if r.request_id == self.request_id)

    @property
    def request_fingerprint(self):
        return fingerprint(self.request)

    @property
    def context(self):
        return self.parent.context

    @property
    def documents(self):
        return self.parent.documents

    @property
    def corrections(self):
        return self.parent.corrections

    @property
    def line_sources(self):
        return self.parent.line_sources
