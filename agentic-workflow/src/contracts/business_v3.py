"""Versioned advisory matching wire types; no provider or persistence imports."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from src.contracts.business_transport import (
    BusinessApplicationRequest,
    BusinessConfiguration,
    Closed,
    Code,
    Fingerprint,
    canonical,
    fingerprint,
    runtime_only,
    shared_check_id,
)
from src.contracts.business_v2 import (
    BusinessCapabilityV2,
    BusinessCitationV2,
    BusinessResultV2,
    BusinessStatusV2,
    BusinessSubmissionV2,
)

SafeText = Annotated[
    str, Field(min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9._:/-]*$")
]
Money = Annotated[str, Field(pattern=r"^(0|[1-9][0-9]{0,8})(\.[0-9]{1,9})?$")]


class MatchingLimits(Closed):
    case_requests: Annotated[int, Field(ge=1, le=8)] = 4
    batch_requests: Annotated[int, Field(ge=1, le=24)] = 6
    tool_calls: Annotated[int, Field(ge=1, le=6)] = 6
    tool_bytes: Annotated[int, Field(ge=1, le=16384)] = 16384
    input_tokens: Annotated[int, Field(ge=1, le=32768)] = 8192
    output_tokens: Annotated[int, Field(ge=1, le=1024)] = 1024
    payload_bytes: Annotated[int, Field(ge=1, le=65536)] = 65536
    case_seconds: Annotated[int, Field(ge=1, le=60)] = 60
    registry_cases: Annotated[int, Field(ge=1, le=3)] = 3


class MatchingConfiguration(Closed):
    mode: Literal["deterministic", "openai"] = "deterministic"
    model: SafeText | None = None
    prompt_version: Literal["matching-prompt-v1", "matching-prompt-v2"] = (
        "matching-prompt-v1"
    )
    tool_version: Literal["matching-tools-v1"] = "matching-tools-v1"
    schema_version: Literal["matching-investigation-v1"] = "matching-investigation-v1"
    limits: MatchingLimits = MatchingLimits()
    authorized_run_id: UUID | None = None
    run_requests: Annotated[int, Field(ge=1, le=100)] | None = None
    run_spend_usd: Money | None = None
    batch_spend_usd: Money | None = None
    input_usd_per_million: Money | None = None
    output_usd_per_million: Money | None = None

    @model_validator(mode="after")
    def selection(self):
        live = self.mode == "openai"
        values = (
            self.model,
            self.authorized_run_id,
            self.run_requests,
            self.run_spend_usd,
            self.batch_spend_usd,
            self.input_usd_per_million,
            self.output_usd_per_million,
        )
        if live and any(v is None for v in values):
            raise ValueError("matching_configuration_incomplete")
        if not live and any(v is not None for v in values):
            raise ValueError("unexpected_live_configuration")
        if live:
            from decimal import Decimal

            if any(
                Decimal(v) <= 0
                for v in (
                    self.run_spend_usd,
                    self.batch_spend_usd,
                    self.input_usd_per_million,
                    self.output_usd_per_million,
                )
            ):
                raise ValueError("matching_price_or_budget_invalid")
            if Decimal(self.batch_spend_usd) > Decimal(self.run_spend_usd):
                raise ValueError("matching_batch_budget_exceeds_run")
        return self


class BusinessConfigurationV3(BusinessConfiguration):
    matching: MatchingConfiguration = MatchingConfiguration()


class BusinessApplicationRequestV3(BusinessApplicationRequest):
    configuration: BusinessConfigurationV3


class BusinessSubmissionV3(BusinessSubmissionV2):
    transport_version: Literal["durable-business-v3"] = "durable-business-v3"
    mapping_version: Literal["application-source-v3"] = "application-source-v3"
    graph_version: Literal["business-pipeline-v2"] = "business-pipeline-v2"
    request: BusinessApplicationRequestV3

    @model_validator(mode="after")
    def live_capacity(self):
        config = self.request.configuration.matching
        if (
            config.mode == "openai"
            and len(self.context.registry) > config.limits.registry_cases
        ):
            raise ValueError("matching_live_batch_capacity_exceeded")
        return self


class MatchingDecision(Closed):
    relation: Literal["supplier", "po", "po_line"]
    source: Annotated[str, Field(min_length=1, max_length=256)]
    target_id: UUID | None
    disposition: Literal["suggestion", "abstention"]
    evidence: Annotated[list[BusinessCitationV2], Field(max_length=32)]
    hypothesis: Literal[
        "possible_supplier_alias",
        "possible_po_reference",
        "possible_line_description",
        "insufficient_evidence",
    ]
    uncertainty: Literal["unconfirmed", "insufficient_evidence"]

    @model_validator(mode="after")
    def advisory(self):
        suggested = self.disposition == "suggestion"
        if suggested != (self.target_id is not None):
            raise ValueError("matching_decision_target_mismatch")
        if suggested and (
            len(self.evidence) < 2
            or self.uncertainty != "unconfirmed"
            or self.hypothesis == "insufficient_evidence"
        ):
            raise ValueError("matching_suggestion_support_required")
        if not suggested and (
            self.hypothesis != "insufficient_evidence"
            or self.uncertainty != "insufficient_evidence"
        ):
            raise ValueError("matching_abstention_mismatch")
        if (
            suggested
            and self.hypothesis
            != {
                "supplier": "possible_supplier_alias",
                "po": "possible_po_reference",
                "po_line": "possible_line_description",
            }[self.relation]
        ):
            raise ValueError("matching_hypothesis_relation_mismatch")
        return self


class MatchingToolArguments(Closed):
    relation: Literal["supplier", "po", "po_line"]
    source_id: Annotated[str, Field(min_length=1, max_length=256)]
    candidate_id: UUID | None = None


class MatchingToolObservation(Closed):
    call_id: SafeText
    name: Literal["list_match_candidates", "inspect_candidate_evidence"]
    arguments: MatchingToolArguments
    result_json: Annotated[str, Field(min_length=2, max_length=16384)]
    result_fingerprint: Fingerprint

    @model_validator(mode="after")
    def content(self):
        import hashlib
        import json

        raw = self.result_json.encode()
        if (
            len(raw) > 16384
            or hashlib.sha256(raw).hexdigest() != self.result_fingerprint
        ):
            raise ValueError("matching_tool_integrity")
        value = json.loads(self.result_json)
        runtime_only(value)
        if canonical(value) != self.result_json or not isinstance(value, dict):
            raise ValueError("matching_tool_noncanonical")
        if (self.name == "inspect_candidate_evidence") != (
            self.arguments.candidate_id is not None
        ):
            raise ValueError("matching_tool_arguments")
        return self


class MatchingCallRecord(Closed):
    ordinal: Annotated[int, Field(ge=1, le=8)]
    requested_model: SafeText
    returned_model: SafeText | None = None
    outcome: Literal[
        "completed",
        "refused",
        "invalid_response",
        "connection",
        "timeout",
        "rate_limit",
        "server",
        "indeterminate",
        "cancelled",
    ]
    input_tokens: Annotated[int, Field(ge=0, le=32768)] | None = None
    output_tokens: Annotated[int, Field(ge=0, le=1024)] | None = None
    reserved_usd: Money
    response_json: Annotated[str, Field(max_length=65536)] | None = None

    @model_validator(mode="after")
    def response(self):
        if self.response_json is not None:
            import json

            if len(self.response_json.encode()) > 65536:
                raise ValueError("matching_response_capacity")
            value = json.loads(self.response_json)
            runtime_only(value)
            if canonical(value) != self.response_json:
                raise ValueError("matching_response_noncanonical")
        if self.outcome == "completed" and (
            self.returned_model is None or self.response_json is None
        ):
            raise ValueError("matching_completed_record_incomplete")
        return self


class MatchingInvestigation(Closed):
    schema_version: Literal["matching-investigation-v1"] = "matching-investigation-v1"
    investigation_id: UUID
    organization_id: UUID
    batch_id: UUID
    snapshot_id: UUID
    case_id: UUID
    input_revision: Annotated[str, Field(pattern=r"^[1-9][0-9]{0,18}$")]
    context_fingerprint: Fingerprint
    configuration_fingerprint: Fingerprint
    view_fingerprint: Fingerprint
    provider: Literal["openai"] | None
    state: Literal[
        "disabled", "not_needed", "suggested", "abstained", "unavailable", "failed"
    ]
    failure_code: Code | None = None
    decisions: Annotated[list[MatchingDecision], Field(max_length=1000)] = []
    calls: Annotated[list[MatchingCallRecord], Field(max_length=8)] = []
    tools: Annotated[list[MatchingToolObservation], Field(max_length=6)] = []

    @model_validator(mode="after")
    def consistency(self):
        runtime_only(self.model_dump(mode="json"))
        if (self.state in {"failed", "unavailable"}) != (self.failure_code is not None):
            raise ValueError("matching_failure_state_mismatch")
        if self.state in {"disabled", "not_needed", "unavailable"} and (
            self.calls or self.tools or self.decisions
        ):
            raise ValueError("matching_nonparticipation_mismatch")
        if self.state == "disabled" and self.provider is not None:
            raise ValueError("matching_disabled_provider")
        if self.calls and self.provider != "openai":
            raise ValueError("matching_provider_required")
        if [c.ordinal for c in self.calls] != list(range(1, len(self.calls) + 1)):
            raise ValueError("matching_call_order")
        if len({t.call_id for t in self.tools}) != len(self.tools):
            raise ValueError("matching_duplicate_tool_call")
        if len({(d.relation, d.source) for d in self.decisions}) != len(self.decisions):
            raise ValueError("matching_duplicate_decision")
        if self.state in {"suggested", "abstained"}:
            if (
                not self.decisions
                or not self.calls
                or self.calls[-1].outcome != "completed"
            ):
                raise ValueError("matching_live_success_evidence_required")
            if (self.state == "suggested") != any(
                d.disposition == "suggestion" for d in self.decisions
            ):
                raise ValueError("matching_success_state_mismatch")
        elif self.decisions:
            raise ValueError("matching_failure_has_decisions")
        return self


class BusinessResultV3(BusinessResultV2):
    transport_version: Literal["durable-business-v3"] = "durable-business-v3"
    mapping_version: Literal["application-source-v3"] = "application-source-v3"
    graph_version: Literal["business-pipeline-v2"] = "business-pipeline-v2"
    execution_kind: Literal["assisted-business"] = "assisted-business"
    configuration: BusinessConfigurationV3
    investigations: Annotated[
        list[MatchingInvestigation], Field(min_length=1, max_length=3)
    ]
    model_version: SafeText | None = None
    prompt_version: Literal["matching-prompt-v1", "matching-prompt-v2"] | None = None
    provider_attempts: Annotated[int, Field(ge=0, le=24)] = 0

    @model_validator(mode="after")
    def investigation_index(self):
        config = self.configuration.matching
        if len({i.case_id for i in self.investigations}) != len(self.investigations):
            raise ValueError("matching_duplicate_case")
        if {i.case_id for i in self.investigations} != set(self.case_findings):
            raise ValueError("matching_incomplete_registry")
        if any(
            i.organization_id != self.organization_id
            or i.snapshot_id != self.snapshot_id
            or i.batch_id != self.batch_id
            for i in self.investigations
        ):
            raise ValueError("matching_foreign_identity")
        if (
            self.provider_attempts > config.limits.batch_requests
            or sum(len(i.calls) for i in self.investigations)
            > config.limits.batch_requests
            or any(
                len(i.calls) > config.limits.case_requests
                or len(i.tools) > config.limits.tool_calls
                or any(
                    c.input_tokens is not None
                    and c.input_tokens > config.limits.input_tokens
                    for c in i.calls
                )
                for i in self.investigations
            )
        ):
            raise ValueError("matching_frozen_limits_exceeded")
        # Attempts on shared cached investigations are historical; this field counts
        # actual dispatches in this execution, never the sum of replayed calls.
        if config.mode == "deterministic":
            if (
                self.provider_attempts
                or self.model_version
                or self.prompt_version
                or any(i.state != "disabled" for i in self.investigations)
            ):
                raise ValueError("matching_deterministic_attribution")
        elif (
            self.model_version != config.model
            or self.prompt_version != config.prompt_version
        ):
            raise ValueError("matching_live_attribution")
        return self


class BusinessStatusV3(BusinessStatusV2):
    transport_version: Literal["durable-business-v3"] = "durable-business-v3"
    result: BusinessResultV3 | None = None


def validate_business_identity(value, envelope, *, result_type=BusinessResultV3):
    """Consumer-local correlation and source authority, independent of the engine."""
    result = result_type.model_validate_json(canonical(value))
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


class BusinessCapabilityV3(BusinessCapabilityV2):
    transport_version: Literal["durable-business-v3"] = "durable-business-v3"
    mapping_version: Literal["application-source-v3"] = "application-source-v3"
    graph_version: Literal["business-pipeline-v2"] = "business-pipeline-v2"
    max_registry_cases: Literal[3] = 3
