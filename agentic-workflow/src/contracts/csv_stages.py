"""Versioned compact CSV stages. Legacy schemas and their limits stay intact."""

import hashlib
from typing import Annotated, Literal

from pydantic import Field, model_validator

from src.contracts.business import Closed, Id, Revision
from src.contracts.business_transport import canonical, fingerprint, runtime_only
from src.contracts.business_v3 import BusinessConfigurationV3, MatchingInvestigation
from src.contracts.extraction import (
    Correction,
    Document,
    Identity,
    ProposalField,
    ValidatedField,
)
from src.contracts.matching import (
    Binding,
    Candidates,
    Confirmation,
    Link,
    ReceiptAssociation,
    Reference,
    Suggestions,
)
from src.contracts.reconciliation import Check, Provenance, Rejection

MAX_STAGE_BYTES = 32 * 1024 * 1024
MAX_CSV_FIELDS = 20000


def bounded(value):
    data = value.model_dump(mode="json")
    runtime_only(data)
    if len(canonical(data).encode()) > MAX_STAGE_BYTES:
        raise ValueError("csv_stage_capacity")


class CsvMemberInput(Closed):
    identity: Identity
    invoice_document_id: Id
    invoice_group: Annotated[str, Field(min_length=1, max_length=256)]
    corrections: Annotated[tuple[Correction, ...], Field(max_length=1000)] = ()
    confirmations: Annotated[tuple[Confirmation, ...], Field(max_length=1000)] = ()
    rejection: Rejection | None = None


class CsvEvidence(Closed):
    schema_version: Literal["csv-evidence-v2"] = "csv-evidence-v2"
    organization_id: Id
    batch_id: Id
    snapshot_id: Id
    context_generation: Revision
    configuration: BusinessConfigurationV3
    rule_definition: dict
    members: Annotated[tuple[CsvMemberInput, ...], Field(min_length=1, max_length=100)]
    documents: Annotated[tuple[Document, ...], Field(min_length=4, max_length=4)]
    bindings: Annotated[tuple[Binding, ...], Field(max_length=210)]
    suppliers_complete: bool
    purchase_orders_complete: bool
    receipts_complete: bool

    @model_validator(mode="after")
    def membership(self):
        docs = {d.document_id for d in self.documents}
        if len(docs) != 4:
            raise ValueError("csv_document_membership")
        records, counts, kinds, groups = set(), {}, set(), set()
        for doc in self.documents:
            if (
                doc.profile != "csv"
                or doc.organization_id != self.organization_id
                or doc.snapshot_id != self.snapshot_id
                or hashlib.sha256(doc.content.encode()).hexdigest() != doc.content_hash
            ):
                raise ValueError("csv_evidence_identity")
            kind_set = {r.kind for r in doc.records}
            if len(kind_set) != 1:
                raise ValueError("csv_document_kind")
            kind = next(iter(kind_set))
            if kind not in {"invoice", "supplier", "po", "receipt"} or kind in kinds:
                raise ValueError("csv_document_kind")
            kinds.add(kind)
            counts[kind] = len(doc.records)
            for record in doc.records:
                if record.source_record_id in records:
                    raise ValueError("csv_duplicate_record")
                records.add(record.source_record_id)
                if kind == "invoice":
                    if record.group is None:
                        raise ValueError("csv_invoice_group")
                    groups.add((doc.document_id, record.group))
        if (
            counts.get("invoice", 0) > 1000
            or len(groups) > 100
            or any(
                counts.get(k, 0) > cap
                for k, cap in {"supplier": 10, "po": 100, "receipt": 100}.items()
            )
            or sum(len(d.content.encode()) for d in self.documents) > 10_000_000
        ):
            raise ValueError("csv_evidence_capacity")
        expected = {
            r.source_record_id
            for d in self.documents
            for r in d.records
            if r.kind != "invoice"
        }
        if (
            {b.source_record_id for b in self.bindings} != expected
            or len({b.source_record_id for b in self.bindings}) != len(self.bindings)
            or len({b.record_id for b in self.bindings}) != len(self.bindings)
        ):
            raise ValueError("csv_binding_membership")
        member_cases = set()
        member_groups = set()
        for member in self.members:
            identity = member.identity
            if (
                identity.organization_id != self.organization_id
                or identity.snapshot_id != self.snapshot_id
                or identity.batch_context_version != self.context_generation
                or identity.case_id in member_cases
                or (member.invoice_document_id, member.invoice_group) in member_groups
            ):
                raise ValueError("csv_member_identity")
            member_cases.add(identity.case_id)
            member_groups.add((member.invoice_document_id, member.invoice_group))
            if any(c.identity != identity for c in member.confirmations):
                raise ValueError("csv_confirmation_identity")
            if len({c.confirmation_id for c in member.confirmations}) != len(
                member.confirmations
            ) or len({(c.relation, c.source) for c in member.confirmations}) != len(
                member.confirmations
            ):
                raise ValueError("csv_duplicate_confirmation")
            if any(
                (c.organization_id, c.case_id, c.input_revision)
                != (identity.organization_id, identity.case_id, identity.input_revision)
                for c in member.corrections
            ):
                raise ValueError("csv_correction_identity")
            if len({c.correction_id for c in member.corrections}) != len(
                member.corrections
            ) or len({c.field_path for c in member.corrections}) != len(
                member.corrections
            ):
                raise ValueError("csv_duplicate_correction")
        if member_groups != groups:
            raise ValueError("csv_member_groups")
        if (
            fingerprint(self.rule_definition)
            != self.configuration.definition_fingerprint
        ):
            raise ValueError("csv_rule_identity")
        bounded(self)
        return self


class CsvProposal(Closed):
    schema_version: Literal["csv-proposal-v2"] = "csv-proposal-v2"
    fields: Annotated[tuple[ProposalField, ...], Field(max_length=MAX_CSV_FIELDS)]


class CsvExtractionRequest(Closed):
    schema_version: Literal["csv-extraction-v2"] = "csv-extraction-v2"
    identity: Identity
    evidence_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    invoice_document_id: Id
    invoice_group: Annotated[str, Field(min_length=1, max_length=256)]
    corrections: Annotated[tuple[Correction, ...], Field(max_length=1000)] = ()

    @model_validator(mode="after")
    def authority(self):
        if (
            len({c.correction_id for c in self.corrections}) != len(self.corrections)
            or len({c.field_path for c in self.corrections}) != len(self.corrections)
            or any(
                (c.organization_id, c.case_id, c.input_revision)
                != (
                    self.identity.organization_id,
                    self.identity.case_id,
                    self.identity.input_revision,
                )
                for c in self.corrections
            )
        ):
            raise ValueError("csv_correction_identity")
        return self

    def verify_evidence(self, evidence, *, digest=None):
        expected = next(
            (
                m
                for m in evidence.members
                if m.identity.case_id == self.identity.case_id
            ),
            None,
        )
        if (
            self.evidence_fingerprint != (digest or fingerprint(evidence))
            or self.identity.organization_id != evidence.organization_id
            or self.identity.snapshot_id != evidence.snapshot_id
            or self.identity.batch_context_version != evidence.context_generation
            or not any(
                d.document_id == self.invoice_document_id
                and any(
                    r.kind == "invoice" and r.group == self.invoice_group
                    for r in d.records
                )
                for d in evidence.documents
            )
            or expected is None
            or self.identity != expected.identity
            or self.invoice_document_id != expected.invoice_document_id
            or self.invoice_group != expected.invoice_group
            or self.corrections != expected.corrections
        ):
            raise ValueError("csv_extraction_membership")


class CsvExtractionResult(Closed):
    schema_version: Literal["csv-extraction-result-v2"] = "csv-extraction-result-v2"
    identity: Identity
    evidence_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    fields: Annotated[tuple[ValidatedField, ...], Field(max_length=MAX_CSV_FIELDS)]
    blockers: tuple[str, ...]
    limitations: tuple[()] = ()
    method: Literal["normalized"] = "normalized"
    provider_attempts: Literal[0] = 0
    production_eligible: Literal[False] = False


class CsvReferences(Closed):
    schema_version: Literal["csv-references-v2"] = "csv-references-v2"
    evidence_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    references: Annotated[tuple[Reference, ...], Field(max_length=210)]
    receipts: Annotated[tuple[ReceiptAssociation, ...], Field(max_length=100)]


class CsvMatchingResult(Closed):
    schema_version: Literal["csv-matching-result-v2"] = "csv-matching-result-v2"
    identity: Identity
    batch_id: Id
    reference_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    links: Annotated[tuple[Link, ...], Field(max_length=3000)]
    confirmations: Annotated[tuple[Confirmation, ...], Field(max_length=1000)] = ()
    candidates: Annotated[tuple[Candidates, ...], Field(max_length=1000)]
    receipt_context_complete: bool
    blockers: tuple[str, ...]
    suggestions: Suggestions = Suggestions()
    warnings: tuple[str, ...] = ()
    investigation: MatchingInvestigation | None = None
    production_eligible: Literal[False] = False


class CsvObservation(Closed):
    schema_version: Literal["csv-observation-v2"] = "csv-observation-v2"
    request: CsvExtractionRequest
    extraction: CsvExtractionResult
    matching: CsvMatchingResult
    rejection: Rejection | None = None

    @model_validator(mode="after")
    def identities(self):
        if (
            self.request.identity != self.extraction.identity
            or self.request.identity != self.matching.identity
            or self.request.evidence_fingerprint != self.extraction.evidence_fingerprint
        ):
            raise ValueError("csv_observation_identity")
        bounded(self)
        return self


class CsvReconciliationRequest(Closed):
    schema_version: Literal["csv-reconciliation-v2"] = "csv-reconciliation-v2"
    evidence: CsvEvidence
    references: CsvReferences
    observations: Annotated[
        tuple[CsvObservation, ...], Field(min_length=1, max_length=100)
    ]
    registry_complete: Literal[True] = True

    @model_validator(mode="after")
    def membership(self):
        digest = fingerprint(self.evidence)
        ref_digest = fingerprint(self.references)
        if self.references.evidence_fingerprint != digest:
            raise ValueError("csv_reference_identity")
        identities, actual = set(), set()
        for member in self.observations:
            member.request.verify_evidence(self.evidence, digest=digest)
            case = member.request.identity.case_id
            group = (member.request.invoice_document_id, member.request.invoice_group)
            if case in identities or group in actual:
                raise ValueError("csv_duplicate_member")
            identities.add(case)
            actual.add(group)
            if (
                member.matching.batch_id != self.evidence.batch_id
                or member.matching.reference_fingerprint != ref_digest
            ):
                raise ValueError("csv_matching_identity")
        expected = {
            (d.document_id, r.group)
            for d in self.evidence.documents
            for r in d.records
            if r.kind == "invoice"
        }
        if actual != expected:
            raise ValueError("csv_incomplete_registry")
        bounded(self)
        return self


class CsvReconciliationResult(Closed):
    schema_version: Literal["csv-reconciliation-result-v2"] = (
        "csv-reconciliation-result-v2"
    )
    organization_id: Id
    batch_id: Id
    snapshot_id: Id
    context_generation: Revision
    request_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    checks: Annotated[tuple[Check, ...], Field(max_length=50000)]
    provenance: Annotated[tuple[Provenance, ...], Field(max_length=100000)]
    blockers: tuple[str, ...]
    case_ids: Annotated[tuple[Id, ...], Field(min_length=1, max_length=100)]
    case_blockers: dict[Id, tuple[str, ...]]
    investigations: Annotated[tuple[MatchingInvestigation, ...], Field(max_length=100)]
    production_eligible: Literal[False] = False

    @model_validator(mode="after")
    def membership(self):
        if len(set(self.case_ids)) != len(self.case_ids) or len(
            {c.id for c in self.checks}
        ) != len(self.checks):
            raise ValueError("csv_result_membership")
        if set(self.case_blockers) != set(self.case_ids):
            raise ValueError("csv_result_blocker_membership")
        if len({i.case_id for i in self.investigations}) != len(
            self.investigations
        ) or any(
            str(i.case_id) not in self.case_ids
            or str(i.organization_id) != self.organization_id
            or str(i.batch_id) != self.batch_id
            or str(i.snapshot_id) != self.snapshot_id
            for i in self.investigations
        ):
            raise ValueError("csv_result_investigation_membership")
        if any(
            p.case_id not in self.case_ids for c in self.checks for p in c.participants
        ):
            raise ValueError("csv_foreign_participant")
        bounded(self)
        return self
