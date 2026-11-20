"""Independent closed 039 wire contract. No workflow implementation imports."""

import hashlib
import json
from typing import Annotated, Literal
from uuid import UUID, uuid5

from pydantic import BaseModel, ConfigDict, Field, JsonValue, model_validator

MAX_INPUT = 16 * 1024 * 1024
MAX_OUTPUT = 32 * 1024 * 1024
MAX_CASES = 100
MAX_DOCUMENTS = 16
MAX_RECORDS = 1000
MAX_LINES = 1000
MAX_SOURCE_BYTES = 10_000_000
Fingerprint = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Revision = Annotated[str, Field(pattern=r"^[1-9][0-9]{0,18}$")]
Code = Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{0,79}$")]
RESERVED = {
    "password",
    "token",
    "secret",
    "credentials",
    "storage_key",
    "private_path",
    "fixture_id",
    "family_id",
    "split",
    "generator_seed",
    "expected_outcome",
    "ground_truth",
    "labels",
}


def canonical(value):
    if isinstance(value, BaseModel):
        value = value.model_dump(mode="json")
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        allow_nan=False,
    )


def fingerprint(value):
    return hashlib.sha256(canonical(value).encode()).hexdigest()


def shared_check_id(snapshot_id, rule_set_id, check_type, subject):
    return uuid5(
        UUID(str(snapshot_id)),
        canonical(
            {
                "rule_set_id": str(rule_set_id),
                "check_type": check_type,
                "subject": subject,
                "scope": "po_line",
            }
        ),
    )


def runtime_only(value):
    if isinstance(value, dict):
        if any(k.lower() in RESERVED for k in value):
            raise ValueError("reserved_runtime_field")
        for item in value.values():
            runtime_only(item)
    elif isinstance(value, list):
        for item in value:
            runtime_only(item)


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)


class BusinessDocument(Closed):
    document_id: UUID
    occurrence_id: UUID
    content_hash: Fingerprint
    normalization_id: UUID
    profile: Literal["csv", "eml"]
    content: Annotated[str, Field(max_length=MAX_SOURCE_BYTES)]
    source_records: Annotated[list[dict[str, JsonValue]], Field(max_length=MAX_RECORDS)]
    source_rows: Annotated[list[dict[str, JsonValue]], Field(max_length=MAX_RECORDS)]
    normalization_references: Annotated[
        list[dict[str, JsonValue]], Field(max_length=20000)
    ]

    @model_validator(mode="after")
    def integrity(self):
        if hashlib.sha256(self.content.encode()).hexdigest() != self.content_hash:
            raise ValueError("source_hash_mismatch")
        runtime_only(self.model_dump(mode="json"))
        records = {r.get("id") for r in self.source_records}
        if len(records) != len(self.source_records) or any(
            r.get("document_id") != str(self.document_id) for r in self.source_records
        ):
            raise ValueError("source_record_membership")
        if any(r.get("source_record_id") not in records for r in self.source_rows):
            raise ValueError("source_row_membership")
        return self


class BusinessConfiguration(Closed):
    business_pack_id: Literal["procure_to_pay"]
    pack_version: Literal["fixture-v0.1"]
    rule_set_id: UUID
    schema_version: Literal["application-analysis-v1"]
    evaluator_version: Literal["fixture-v0.1-zero-v1"]
    definition_fingerprint: Fingerprint


class BusinessApplicationRequest(Closed):
    schema_version: Literal["application-analysis-v1"]
    request_id: UUID
    organization_id: UUID
    case_id: UUID
    batch_id: UUID
    case_revision_id: UUID
    input_revision: Revision
    expected_case_version: Revision
    snapshot_id: UUID
    snapshot_analysis_id: UUID
    context_generation: Revision
    configuration: BusinessConfiguration
    rule_definition: dict[str, JsonValue]
    case_input: dict[str, JsonValue]
    context_fingerprint: Fingerprint


class BusinessContext(Closed):
    schema_version: Literal["application-analysis-v1"]
    context_generation: Revision
    registry: Annotated[
        list[dict[str, JsonValue]], Field(min_length=1, max_length=MAX_CASES)
    ]
    reference_records: Annotated[
        list[dict[str, JsonValue]], Field(max_length=MAX_RECORDS)
    ]
    receipts: Annotated[list[dict[str, JsonValue]], Field(max_length=MAX_RECORDS)]
    links: Annotated[list[dict[str, JsonValue]], Field(max_length=5000)]
    findings: Annotated[list[dict[str, JsonValue]], Field(max_length=20000)]
    completeness: dict[str, JsonValue]
    provenance: Annotated[list[dict[str, JsonValue]], Field(max_length=50000)]


class BusinessSubmission(Closed):
    transport_version: Literal["durable-business-v1"] = "durable-business-v1"
    mapping_version: Literal["application-source-v1"] = "application-source-v1"
    graph_version: Literal["business-pipeline-v1"] = "business-pipeline-v1"
    request: BusinessApplicationRequest
    request_fingerprint: Fingerprint
    context: BusinessContext
    documents: Annotated[
        list[BusinessDocument], Field(min_length=1, max_length=MAX_DOCUMENTS)
    ]
    corrections: Annotated[list[dict[str, JsonValue]], Field(max_length=1000)]
    line_sources: Annotated[list[dict[str, str]], Field(max_length=MAX_LINES)]

    @model_validator(mode="after")
    def integrity(self):
        req = self.request
        data = self.model_dump(mode="json")
        runtime_only(data)
        if (
            fingerprint(req) != self.request_fingerprint
            or fingerprint(self.context) != req.context_fingerprint
        ):
            raise ValueError("snapshot_fingerprint_mismatch")
        if fingerprint(req.rule_definition) != req.configuration.definition_fingerprint:
            raise ValueError("policy_fingerprint_mismatch")
        if self.context.context_generation != req.context_generation:
            raise ValueError("context_revision_mismatch")
        registry = {r.get("case_id"): r for r in self.context.registry}
        if (
            len(registry) != len(self.context.registry)
            or registry.get(str(req.case_id)) != req.case_input
        ):
            raise ValueError("registry_membership")
        if (
            req.case_input.get("revision_id") != str(req.case_revision_id)
            or req.case_input.get("input_revision") != req.input_revision
        ):
            raise ValueError("input_revision_mismatch")
        if sum(len(r.get("lines", [])) for r in registry.values()) > MAX_LINES:
            raise ValueError("workflow_capacity_exceeded")
        docs = {str(d.document_id): d for d in self.documents}
        evidence = self.context.completeness.get("evidence", [])
        if len(docs) != len(self.documents) or set(docs) != set(
            self.context.completeness.get("included_document_ids", [])
        ):
            raise ValueError("document_membership")
        if len(evidence) != len(docs):
            raise ValueError("evidence_membership")
        for item in evidence:
            doc = docs.get(item.get("document_id"))
            if doc is None or any(
                str(getattr(doc, k)) != str(item.get(k))
                for k in ("occurrence_id", "content_hash", "normalization_id")
            ):
                raise ValueError("evidence_version_mismatch")
        cases = len(registry)
        # Bound the expanded 048 workload, including repeated reference documents.
        if (
            cases * len(docs) > 256
            or cases * sum(len(d.source_rows) for d in docs.values()) > MAX_RECORDS
        ):
            raise ValueError("workflow_capacity_exceeded")
        if sum(len(d.content.encode()) for d in docs.values()) > MAX_SOURCE_BYTES:
            raise ValueError("workflow_capacity_exceeded")
        if len(canonical(data).encode()) > MAX_INPUT:
            raise ValueError("workflow_capacity_exceeded")
        return self


class BusinessParticipant(Closed):
    case_id: UUID
    line_id: UUID | None = None
    role: Literal["invoice", "confirmed", "potential", "unbounded"]


class BusinessCheck(Closed):
    id: UUID
    check_type: Code
    scope: Literal["invoice", "line", "field", "reference", "po_line"]
    subject: Annotated[str, Field(min_length=1, max_length=256)]
    participants: Annotated[
        list[BusinessParticipant], Field(min_length=1, max_length=1000)
    ]
    execution_state: Literal["completed", "not_run", "processing_failed"]
    result: Literal["pass", "fail", "unable_to_evaluate"] | None
    issue_category: Literal["business", "input", "unsupported", "processing"] | None
    compared: dict[str, str | None]
    provenance_ids: Annotated[list[str], Field(max_length=1000)]

    @model_validator(mode="after")
    def execution(self):
        if (self.execution_state == "completed") != (self.result is not None):
            raise ValueError("check_execution_mismatch")
        return self


class PipelineTransportResult(Closed):
    transport_version: Literal["durable-business-v1"]
    graph_version: Literal["business-pipeline-v1"]
    request_id: UUID
    organization_id: UUID
    batch_id: UUID
    case_id: UUID
    case_revision_id: UUID
    input_revision: Revision
    expected_case_version: Revision
    snapshot_id: UUID
    context_generation: Revision
    request_fingerprint: Fingerprint
    envelope_fingerprint: Fingerprint
    configuration: BusinessConfiguration
    checks: Annotated[list[BusinessCheck], Field(max_length=10000)]
    provenance: Annotated[list[dict[str, JsonValue]], Field(max_length=50000)]
    explanations: Annotated[list[dict[str, JsonValue]], Field(max_length=1000)]
    model_version: Annotated[str, Field(max_length=256)] | None
    prompt_version: Annotated[str, Field(max_length=256)] | None
    production_eligible: Literal[False] = False


class BusinessStatus(Closed):
    transport_version: Literal["durable-business-v1"]
    request_id: UUID
    job_id: UUID
    organization_id: UUID
    case_id: UUID
    envelope_fingerprint: Fingerprint
    state: Literal["queued", "running", "completed", "failed"]
    result: PipelineTransportResult | None = None
    terminal_error: Code | None = None

    @model_validator(mode="after")
    def output(self):
        if (self.state == "completed") != (self.result is not None) or (
            self.state == "failed"
        ) != (self.terminal_error is not None):
            raise ValueError("status_output_mismatch")
        return self


class BusinessCapability(Closed):
    transport_version: Literal["durable-business-v1"] = "durable-business-v1"
    available: Literal[False] = False
    reason: Literal["business_pipeline_unavailable"] = "business_pipeline_unavailable"
    max_input_bytes: int = MAX_INPUT
    max_output_bytes: int = MAX_OUTPUT


Document = BusinessDocument
Configuration = BusinessConfiguration
ApplicationRequest = BusinessApplicationRequest
Context = BusinessContext
Submission = BusinessSubmission
Participant = BusinessParticipant
Check = BusinessCheck
Result = PipelineTransportResult
Status = BusinessStatus
Capability = BusinessCapability
