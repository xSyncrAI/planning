"""Closed integrated wire types. Independent of graph and persistence code."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from src.contracts.business_transport import (
    MAX_INPUT,
    MAX_OUTPUT,
    BusinessCheck,
    BusinessParticipant,
    BusinessStatus,
    BusinessSubmission,
    Closed,
    Code,
    Fingerprint,
    PipelineTransportResult,
    canonical,
    fingerprint,
    runtime_only,
    shared_check_id,
)


class FrozenRejectionV2(Closed):
    disposition_id: UUID
    actor_id: UUID
    authority_reference: Annotated[
        str, Field(min_length=1, max_length=256, pattern=r"^\S+$")
    ]
    authority_basis: Annotated[str, Field(min_length=1)]
    recorded_at: datetime
    rationale: Annotated[str, Field(min_length=1, max_length=4096)]

    @model_validator(mode="after")
    def authority(self):
        if (
            self.recorded_at.tzinfo is None
            or self.authority_reference != "decision:" + str(self.disposition_id)
            or not self.authority_basis.strip()
            or not self.rationale.strip()
        ):
            raise ValueError("invalid_rejection_authority")
        return self


class BusinessSubmissionV2(BusinessSubmission):
    transport_version: Literal["durable-business-v2"] = "durable-business-v2"
    mapping_version: Literal["application-source-v2"] = "application-source-v2"

    @model_validator(mode="after")
    def rejections(self):
        for member in self.context.registry:
            if member.get("rejected_at") is None:
                if member.get("rejection") is not None:
                    raise ValueError("unexpected_rejection_authority")
                continue
            rejected_at = datetime.fromisoformat(member["rejected_at"])
            rejection = FrozenRejectionV2.model_validate_json(
                canonical(member.get("rejection"))
            )
            if rejected_at.tzinfo is None or rejection.recorded_at > rejected_at:
                raise ValueError("invalid_rejection_timestamp")
        return self


class BusinessCheckV2(BusinessCheck):
    participants: Annotated[list[BusinessParticipant], Field(max_length=1000)]
    codes: Annotated[list[Code], Field(max_length=100)]
    applicability: Annotated[str, Field(max_length=4096)]
    tolerance: Literal["0"]

    @model_validator(mode="after")
    def participation(self):
        if not self.participants and self.scope not in {"po_line", "reference"}:
            raise ValueError("missing_check_participants")
        return self


class BusinessCitationV2(Closed):
    document_id: UUID
    occurrence_id: UUID
    source_record_id: UUID
    content_hash: Fingerprint
    location: dict[str, str | int | None]
    text_raw: Annotated[str, Field(max_length=100000)]


class BusinessProvenanceV2(Closed):
    id: Annotated[str, Field(min_length=1, max_length=256)]
    kind: Literal["source", "correction", "confirmation", "context", "derived"]
    citation: BusinessCitationV2 | None = None
    authority_id: UUID | None = None
    parents: Annotated[list[str], Field(max_length=1000)] = []
    value: Annotated[str, Field(max_length=100000)] | None = None

    @model_validator(mode="after")
    def basis(self):
        if (self.kind == "source") != (self.citation is not None):
            raise ValueError("invalid_provenance_citation")
        if (self.kind in {"correction", "confirmation"}) != (
            self.authority_id is not None
        ):
            raise ValueError("invalid_provenance_authority")
        if self.kind == "derived" and not self.parents:
            raise ValueError("unrooted_result_provenance")
        return self


class BusinessFindingV2(Closed):
    check_id: UUID
    sentence: Annotated[str, Field(min_length=1, max_length=100000)]
    provenance_ids: Annotated[list[str], Field(max_length=1000)]


class BusinessNoticeV2(Closed):
    origin: Annotated[str, Field(min_length=1, max_length=256)]
    case_id: UUID | None
    code: Annotated[str, Field(min_length=1, max_length=256)]
    sentence: Annotated[str, Field(min_length=1, max_length=100000)]


class BusinessVersionsV2(Closed):
    extraction: Literal["extraction-v1"] = "extraction-v1"
    matching: Literal["matching-v1"] = "matching-v1"
    reconciliation: Literal["reconciliation-v1"] = "reconciliation-v1"
    explanation: Literal["explanation-v1"] = "explanation-v1"
    rule: Literal["fixture-v0.1-zero-v1"] = "fixture-v0.1-zero-v1"
    renderer: Literal["check-sentences-v1"] = "check-sentences-v1"
    evaluator: Literal["application-clearance-v1"] = "application-clearance-v1"


class BusinessResultV2(PipelineTransportResult):
    transport_version: Literal["durable-business-v2"] = "durable-business-v2"
    mapping_version: Literal["application-source-v2"] = "application-source-v2"
    execution_kind: Literal["deterministic-business"] = "deterministic-business"
    checks: Annotated[list[BusinessCheckV2], Field(min_length=1, max_length=10000)]
    provenance: Annotated[list[BusinessProvenanceV2], Field(max_length=50000)]
    explanations: Annotated[list[BusinessFindingV2], Field(max_length=10000)]
    notices: Annotated[list[BusinessNoticeV2], Field(max_length=10000)]
    selected_ids: Annotated[list[UUID], Field(max_length=10000)]
    case_findings: dict[UUID, list[UUID]]
    blockers: dict[UUID, list[str]]
    versions: BusinessVersionsV2 = BusinessVersionsV2()
    model_version: None = None
    prompt_version: None = None
    provider_attempts: Literal[0] = 0

    @model_validator(mode="after")
    def references(self):
        runtime_only(self.model_dump(mode="json"))
        checks = {c.id: c for c in self.checks}
        nodes = {p.id: p for p in self.provenance}
        findings = {f.check_id: f for f in self.explanations}
        if len(checks) != len(self.checks) or len(nodes) != len(self.provenance):
            raise ValueError("duplicate_result_identity")
        if len(findings) != len(self.explanations) or set(findings) != set(checks):
            raise ValueError("incomplete_result_explanations")
        if len(set(self.selected_ids)) != len(self.selected_ids) or set(
            self.selected_ids
        ) != set(checks):
            raise ValueError("incomplete_result_selection")
        visited, active = set(), set()

        def visit(key):
            if key not in nodes or key in active:
                raise ValueError("invalid_result_provenance")
            if key in visited:
                return
            active.add(key)
            for parent in nodes[key].parents:
                visit(parent)
            active.remove(key)
            visited.add(key)

        for key in nodes:
            visit(key)
        for check in checks.values():
            if any(p not in nodes for p in check.provenance_ids):
                raise ValueError("foreign_check_provenance")
            if findings[check.id].provenance_ids != check.provenance_ids:
                raise ValueError("finding_provenance_mismatch")
        if self.case_id not in self.case_findings or set(self.blockers) != set(
            self.case_findings
        ):
            raise ValueError("incomplete_case_index")
        expected = {case: set() for case in self.case_findings}
        for check in self.checks:
            for participant in check.participants:
                if participant.case_id not in expected:
                    raise ValueError("foreign_result_participant")
                expected[participant.case_id].add(check.id)
        if any(
            len(set(ids)) != len(ids) or set(ids) != expected[case]
            for case, ids in self.case_findings.items()
        ):
            raise ValueError("invalid_case_index")
        if len(canonical(self).encode()) > MAX_OUTPUT:
            raise ValueError("workflow_capacity_exceeded")
        return self


class BusinessStatusV2(BusinessStatus):
    transport_version: Literal["durable-business-v2"] = "durable-business-v2"
    result: BusinessResultV2 | None = None


class BusinessCapabilityV2(Closed):
    transport_version: Literal["durable-business-v2"] = "durable-business-v2"
    mapping_version: Literal["application-source-v2"] = "application-source-v2"
    graph_version: Literal["business-pipeline-v1"] = "business-pipeline-v1"
    available: bool
    reason: Literal["business_pipeline_unavailable"] | None
    max_input_bytes: Literal[MAX_INPUT] = MAX_INPUT
    max_output_bytes: Literal[MAX_OUTPUT] = MAX_OUTPUT

    @model_validator(mode="after")
    def availability(self):
        if self.available != (self.reason is None):
            raise ValueError("invalid_capability_state")
        return self


class BusinessChildSuccessV2(Closed):
    kind: Literal["completed"] = "completed"
    result: BusinessResultV2


def validate_business_identity(value, envelope):
    """Consumer-local correlation and source authority, independent of the engine."""
    result = BusinessResultV2.model_validate_json(canonical(value))
    req = envelope.request
    for field in (
        "request_id",
        "organization_id",
        "batch_id",
        "case_id",
        "case_revision_id",
        "input_revision",
        "expected_case_version",
        "snapshot_id",
        "context_generation",
        "configuration",
    ):
        if getattr(result, field) != getattr(req, field):
            raise ValueError("business_result_identity_mismatch")
    if (
        result.request_fingerprint != envelope.request_fingerprint
        or result.envelope_fingerprint != fingerprint(envelope)
    ):
        raise ValueError("business_result_fingerprint_mismatch")
    cases = {
        UUID(m["case_id"]): {UUID(line["line_id"]) for line in m["lines"]}
        for m in envelope.context.registry
    }
    if set(result.case_findings) != set(cases):
        raise ValueError("incomplete_result_registry")
    sources = set()
    for doc in envelope.documents:
        rows = {r["id"]: r for r in doc.source_rows}
        for ref in doc.normalization_references:
            row = rows.get(ref.get("source_row_id"))
            ids = (
                {row["id"], row["source_record_id"]}
                if row
                else {r["id"] for r in doc.source_records}
            )
            for identity in ids:
                sources.add(
                    (
                        str(doc.document_id),
                        str(doc.occurrence_id),
                        doc.content_hash,
                        identity,
                        canonical(
                            {k: v for k, v in ref["location"].items() if v is not None}
                        ),
                        ref["text_raw"],
                    )
                )
    authorities = {op["id"] for cmd in envelope.corrections for op in cmd["operations"]}
    authorities.update(
        link["id"] for link in envelope.context.links if link["state"] == "confirmed"
    )
    for node in result.provenance:
        if node.kind == "source":
            c = node.citation
            location = {k: v for k, v in c.location.items() if v is not None}
            if (
                str(c.document_id),
                str(c.occurrence_id),
                c.content_hash,
                str(c.source_record_id),
                canonical(location),
                c.text_raw,
            ) not in sources:
                raise ValueError("foreign_business_result_citation")
        elif node.kind in {"correction", "confirmation"}:
            if str(node.authority_id) not in authorities:
                raise ValueError("foreign_business_result_authority")
        elif node.kind == "context" and node.value != req.context_fingerprint:
            raise ValueError("foreign_business_result_context")
    for check in result.checks:
        if check.scope == "po_line" and check.id != shared_check_id(
            req.snapshot_id,
            req.configuration.rule_set_id,
            check.check_type,
            check.subject,
        ):
            raise ValueError("unstable_business_shared_check")
        if any(
            p.case_id not in cases
            or (p.line_id is not None and p.line_id not in cases[p.case_id])
            for p in check.participants
        ):
            raise ValueError("foreign_business_result_participant")
    return result
