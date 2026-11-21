"""Immutable investigation construction and provider-free transcript validation."""

import json
from uuid import uuid5

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v3 import MatchingInvestigation
from src.workflows.matching_provider import (
    citation_labels,
    decode_final,
    verify_label_audit,
)

FAILURES = {
    "matching_invalid_response",
    "matching_provider_input_capacity_exceeded",
    "matching_provider_unavailable",
    "matching_request_budget_exhausted",
    "matching_deadline_exhausted",
    "provider_budget_exhausted",
    "matching_budget_exhausted",
    "matching_indeterminate",
    "matching_refused",
}


def record_base(tools, envelope, investigation_id=None):
    identity = tools.identity
    cfg = envelope.request.configuration.matching
    key = canonical(
        dict(
            case=identity.case_id,
            revision=identity.input_revision,
            context=envelope.request.context_fingerprint,
            config=fingerprint(cfg),
        )
    )
    return dict(
        investigation_id=str(
            investigation_id or uuid5(envelope.request.snapshot_id, key)
        ),
        organization_id=identity.organization_id,
        batch_id=str(envelope.request.batch_id),
        snapshot_id=identity.snapshot_id,
        case_id=identity.case_id,
        input_revision=identity.input_revision,
        context_fingerprint=envelope.request.context_fingerprint,
        configuration_fingerprint=fingerprint(cfg),
        view_fingerprint=tools.fingerprint,
    )


def nonparticipating(
    tools, envelope, *, failure="matching_broker_unavailable", investigation_id=None
):
    mode = envelope.request.configuration.matching.mode
    state = (
        "disabled"
        if mode == "deterministic"
        else "not_needed"
        if not tools.relations
        else "unavailable"
    )
    return MatchingInvestigation.model_validate_json(
        canonical(
            dict(
                **record_base(tools, envelope, investigation_id),
                provider=None,
                state=state,
                failure_code=failure if state == "unavailable" else None,
            )
        )
    )


def verify_record(tools, envelope, record):
    record = MatchingInvestigation.model_validate_json(canonical(record))
    base = record_base(tools, envelope, record.investigation_id)
    if any(str(getattr(record, k)) != str(v) for k, v in base.items()):
        raise ValueError("matching_record_identity_mismatch")
    cfg = envelope.request.configuration.matching
    if record.state == "disabled" and cfg.mode != "deterministic":
        raise ValueError("matching_mode_downgrade")
    if record.state == "not_needed" and tools.relations:
        raise ValueError("matching_false_not_needed")
    if record.state in {"suggested", "abstained"} and not tools.relations:
        raise ValueError("matching_unnecessary_participation")
    tool_index = 0
    final = None
    for call in record.calls:
        if call.requested_model != cfg.model:
            raise ValueError("matching_record_model_mismatch")
        if call.response_json is None:
            if call.outcome == "completed":
                raise ValueError("matching_record_response_missing")
            continue
        response = json.loads(call.response_json)
        expected = {"kind", "output", "model", "input_tokens", "output_tokens"}
        if cfg.prompt_version == "matching-prompt-v2" and call.outcome == "completed":
            expected |= {"citation_labels", "provider_output"}
            labels = citation_labels(
                tools.source,
                [json.loads(t.result_json).get("evidence", {}) for t in tools.calls],
            )
            verify_label_audit(response, labels)
        if (
            set(response) != expected
            or response["model"] != call.returned_model
            or response["input_tokens"] != call.input_tokens
            or response["output_tokens"] != call.output_tokens
        ):
            raise ValueError("matching_record_metadata_mismatch")
        if (
            call.outcome not in {"completed", "refused"}
            or response["kind"] != call.outcome
        ):
            raise ValueError("matching_record_outcome_mismatch")
        if call.outcome != "completed":
            continue
        output = response["output"]
        if not isinstance(output, list) or not output:
            raise ValueError("matching_empty_recorded_output")
        if all(o.get("type") == "function_call" for o in output):
            if final is not None:
                raise ValueError("matching_tool_after_final")
            for item in output:
                if set(item) != {"type", "call_id", "name", "arguments"}:
                    raise ValueError("matching_recorded_tool_schema")
                if tool_index >= len(record.tools):
                    # A rejected/unsupported tool can be the cause of a failed
                    # investigation, but cannot support successful conclusions.
                    if record.state == "failed":
                        break
                    raise ValueError("matching_missing_tool_audit")
                observation = record.tools[tool_index]
                if (
                    item["call_id"] != observation.call_id
                    or item["name"] != observation.name
                    or json.loads(item["arguments"])
                    != observation.arguments.model_dump(mode="json", exclude_none=True)
                ):
                    raise ValueError("matching_recorded_tool_mismatch")
                tools.execute(
                    observation.name,
                    observation.arguments.model_dump(mode="json"),
                    observation.call_id,
                )
                if tools.calls[-1] != observation:
                    raise ValueError("matching_tool_replay_mismatch")
                tool_index += 1
        else:
            if final is not None:
                raise ValueError("matching_multiple_final_outputs")
            final = output
    if tool_index != len(record.tools):
        raise ValueError("matching_unattributed_tool_audit")
    if record.state in {"suggested", "abstained"}:
        if final is None or decode_final(tools, final) != record.decisions:
            raise ValueError("matching_recorded_decision_mismatch")
    return record


class RecordedInvestigator:
    def __init__(self, records, dispatches=0):
        self.records = {str(i.case_id): i for i in records}
        if len(self.records) != len(records):
            raise ValueError("matching_duplicate_replay_case")
        self.dispatches = dispatches

    async def __call__(self, tools, envelope, budget):
        budget.remaining("matching_replay")
        record = self.records.get(tools.identity.case_id)
        if record is None:
            raise ValueError("matching_missing_replay_case")
        return verify_record(tools, envelope, record)
