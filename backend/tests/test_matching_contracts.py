"""Closed 071 contracts preserve deterministic historical bytes and reject lies."""

import copy
import json
from pathlib import Path
from uuid import UUID

import pytest
from pydantic import ValidationError

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v2 import BusinessResultV2, BusinessSubmissionV2
from src.contracts.business_v3 import (
    BusinessSubmissionV3,
    MatchingCallRecord,
    MatchingConfiguration,
    MatchingDecision,
    MatchingInvestigation,
    MatchingLimits,
    MatchingToolObservation,
)

FIXTURE = Path(__file__).parent / "integration" / "application-envelope.json"


def live_config():
    return dict(
        mode="openai",
        model="test-model",
        authorized_run_id="00000000-0000-0000-0000-000000000001",
        run_requests=6,
        run_spend_usd="0.15",
        batch_spend_usd="0.10",
        input_usd_per_million="1",
        output_usd_per_million="2",
    )


def wire(live=False):
    data = json.loads(FIXTURE.read_text())
    data.update(
        transport_version="durable-business-v3",
        mapping_version="application-source-v3",
        graph_version="business-pipeline-v2",
    )
    # Defaults are explicitly materialized before hashing the immutable request.
    cfg = MatchingConfiguration.model_validate_json(
        json.dumps(live_config() if live else {})
    )
    data["request"]["configuration"]["matching"] = cfg.model_dump(mode="json")
    data["request_fingerprint"] = fingerprint(data["request"])
    return data


def test_historical_envelope_is_unchanged_and_new_version_is_explicit():
    original = FIXTURE.read_text()
    old = BusinessSubmissionV2.model_validate_json(original)
    assert canonical(old) == canonical(json.loads(original))
    new = BusinessSubmissionV3.model_validate_json(canonical(wire()))
    assert new.request.configuration.matching.mode == "deterministic"
    assert canonical(new) == canonical(wire())
    with pytest.raises(ValidationError):
        BusinessSubmissionV2.model_validate_json(canonical(wire()))
    with pytest.raises(ValidationError):
        BusinessSubmissionV3.model_validate_json(original)
    bad = wire()
    bad["transport_version"] = "durable-business-v99"
    with pytest.raises(ValidationError):
        BusinessSubmissionV3.model_validate_json(canonical(bad))


def test_frozen_live_configuration_is_hashed_and_bounded():
    data = wire(True)
    new = BusinessSubmissionV3.model_validate_json(canonical(data))
    assert new.request.configuration.matching.limits.case_requests == 4
    bad = copy.deepcopy(data)
    bad["request"]["configuration"]["matching"]["model"] = "changed-model"
    with pytest.raises(ValidationError, match="snapshot_fingerprint_mismatch"):
        BusinessSubmissionV3.model_validate_json(canonical(bad))


@pytest.mark.parametrize(
    "update",
    [
        dict(model=None),
        dict(run_spend_usd="-1"),
        dict(run_requests=True),
        dict(batch_spend_usd="1"),
        dict(input_usd_per_million="0"),
        dict(secret="no"),
    ],
)
def test_invalid_live_settings_fail_closed(update):
    with pytest.raises(ValidationError):
        MatchingConfiguration.model_validate_json(
            canonical({**live_config(), **update})
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("case_requests", 9),
        ("batch_requests", 25),
        ("tool_calls", 7),
        ("tool_bytes", 16385),
        ("input_tokens", 32769),
        ("output_tokens", 1025),
        ("case_seconds", 61),
        ("registry_cases", 4),
        ("case_requests", True),
    ],
)
def test_limits_cannot_be_enlarged(field, value):
    with pytest.raises(ValidationError):
        MatchingLimits.model_validate_json(canonical({field: value}))


def record():
    key = "00000000-0000-0000-0000-000000000001"
    return dict(
        investigation_id=key,
        organization_id=key,
        batch_id=key,
        snapshot_id=key,
        case_id=key,
        input_revision="1",
        context_fingerprint="0" * 64,
        configuration_fingerprint="0" * 64,
        view_fingerprint="0" * 64,
        provider=None,
        state="disabled",
    )


def test_cannot_claim_live_success_without_a_completed_record():
    for state in ("suggested", "abstained"):
        with pytest.raises(
            ValidationError, match="matching_live_success_evidence_required"
        ):
            MatchingInvestigation.model_validate_json(
                canonical({**record(), "provider": "openai", "state": state})
            )
    with pytest.raises(ValidationError, match="matching_failure_state_mismatch"):
        MatchingInvestigation.model_validate_json(
            canonical({**record(), "state": "failed"})
        )


@pytest.mark.parametrize(
    "field,value",
    [
        ("input_tokens", -1),
        ("output_tokens", True),
        ("returned_model", "secret\ntext"),
        ("ordinal", 9),
    ],
)
def test_usage_and_metadata_are_strict(field, value):
    data = dict(
        ordinal=1, requested_model="test-model", outcome="timeout", reserved_usd="0.01"
    )
    with pytest.raises(ValidationError):
        MatchingCallRecord.model_validate_json(canonical({**data, field: value}))


def test_tool_record_hash_scope_and_size():
    data = dict(
        call_id="call-1",
        name="list_match_candidates",
        arguments=dict(relation="supplier", source_id="invoice"),
        result_json="{}",
        result_fingerprint=fingerprint({}),
    )
    MatchingToolObservation.model_validate_json(canonical(data))
    for update in (
        dict(result_json='{"other":1}'),
        dict(name="query_sql"),
        dict(
            arguments=dict(
                relation="supplier",
                source_id="invoice",
                organization_id=str(UUID(int=1)),
            )
        ),
    ):
        with pytest.raises(ValidationError):
            MatchingToolObservation.model_validate_json(canonical({**data, **update}))


def test_abstention_cannot_conceal_a_target():
    data = dict(
        relation="supplier",
        source="invoice",
        target_id=None,
        disposition="abstention",
        evidence=[],
        hypothesis="insufficient_evidence",
        uncertainty="insufficient_evidence",
    )
    MatchingDecision.model_validate_json(canonical(data))
    with pytest.raises(ValidationError):
        MatchingDecision.model_validate_json(
            canonical({**data, "target_id": str(UUID(int=1))})
        )
    with pytest.raises(ValidationError):
        MatchingDecision.model_validate_json(
            canonical(
                {
                    **data,
                    "disposition": "suggestion",
                    "target_id": str(UUID(int=1)),
                    "hypothesis": "possible_supplier_alias",
                    "uncertainty": "unconfirmed",
                }
            )
        )


def test_historical_result_remains_readable():
    path = FIXTURE.parent / "application-result.json"
    value = json.loads(path.read_text())
    result = BusinessResultV2.model_validate_json(canonical(value))
    assert result.provider_attempts == 0 and result.model_version is None


def test_live_capacity_rejects_four_members_without_silently_dropping_them():
    data = wire(True)
    member = data["context"]["registry"][0]
    for index in range(3):
        extra = copy.deepcopy(member)
        extra["case_id"] = str(UUID(int=index + 100))
        data["context"]["registry"].append(extra)
    data["request"]["context_fingerprint"] = fingerprint(data["context"])
    data["request_fingerprint"] = fingerprint(data["request"])
    with pytest.raises(ValidationError, match="matching_live_batch_capacity_exceeded"):
        BusinessSubmissionV3.model_validate_json(canonical(data))


def test_v3_result_preserves_core_and_checks_registry_attribution():
    from src.contracts.business_v3 import BusinessResultV3

    data = json.loads((FIXTURE.parent / "application-result.json").read_text())
    original_checks = copy.deepcopy(data["checks"])
    env = wire()
    data.update(
        transport_version="durable-business-v3",
        mapping_version="application-source-v3",
        graph_version="business-pipeline-v2",
        execution_kind="assisted-business",
        configuration=env["request"]["configuration"],
    )
    data["investigations"] = [
        {
            **record(),
            "investigation_id": str(UUID(int=index + 1)),
            "organization_id": data["organization_id"],
            "batch_id": data["batch_id"],
            "snapshot_id": data["snapshot_id"],
            "case_id": case,
        }
        for index, case in enumerate(data["case_findings"])
    ]
    result = BusinessResultV3.model_validate_json(canonical(data))
    assert result.model_dump(mode="json")["checks"] == original_checks
    with pytest.raises(ValidationError):
        BusinessResultV2.model_validate_json(canonical(data))
    data["investigations"][0]["organization_id"] = str(UUID(int=123))
    with pytest.raises(ValidationError, match="matching_foreign_identity"):
        BusinessResultV3.model_validate_json(canonical(data))


def test_environment_json_selection_accepts_uuid_without_weakening_strict_limits(
    monkeypatch,
):
    from src.config import Settings

    monkeypatch.setenv("SYNCRAI_MATCHING_CONFIGURATION", canonical(live_config()))
    selected = Settings(_env_file=None)
    assert (
        str(selected.matching_configuration.authorized_run_id)
        == live_config()["authorized_run_id"]
    )
    monkeypatch.setenv(
        "SYNCRAI_MATCHING_CONFIGURATION",
        canonical({**live_config(), "run_requests": True}),
    )
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_expanded_limits_are_explicit_and_old_defaults_remain():
    original = MatchingLimits()
    assert (original.case_requests, original.batch_requests, original.input_tokens) == (
        4,
        6,
        8192,
    )
    expanded = MatchingLimits(case_requests=8, batch_requests=24, input_tokens=32768)
    assert expanded.case_requests == 8 and expanded.batch_requests == 24


def test_expanded_case_inspection_accepts_eight_calls_but_not_nine():
    from src.case_models import MatchingAssistancePage

    examples = json.loads(
        (
            Path(__file__).resolve().parents[1] / "contracts/examples/matching.json"
        ).read_text()
    )
    value = next(
        e["value"] for e in examples if e["component"] == "MatchingAssistancePage"
    )
    value["call_count"] = 8
    assert MatchingAssistancePage.model_validate_json(json.dumps(value)).call_count == 8
    value["call_count"] = 9
    with pytest.raises(ValidationError):
        MatchingAssistancePage.model_validate_json(json.dumps(value))
