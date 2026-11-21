"""Independent application acceptance of recorded v3 producer examples."""

import copy
import json
from pathlib import Path
from uuid import UUID

import pytest

from src.business_policy import outcome, validate
from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v3 import BusinessSubmissionV3

ROOT = Path(__file__).parent / "integration"


def inputs(exact=False):
    prefix = "matching-exact" if exact else "matching-alias"
    envelope = BusinessSubmissionV3.model_validate_json(
        (ROOT / (prefix + "-envelope.json")).read_text()
    )
    result = json.loads((ROOT / (prefix + "-result.json")).read_text())
    return envelope, result


def test_application_accepts_real_offline_producer_shapes_without_graph_imports():
    for exact in (False, True):
        env, value = inputs(exact)
        result = validate(value, env)
        assert result.investigations[0].state == (
            "not_needed" if exact else "suggested"
        )
        assert outcome(value, env) == ("auto_cleared" if exact else "awaiting_review")


@pytest.mark.parametrize(
    "mutation",
    [
        "case",
        "revision",
        "config",
        "candidate",
        "source",
        "citation",
        "inspection",
        "candidate_set",
        "evidence_value",
        "attribution",
    ],
)
def test_corrupt_advice_cannot_import(mutation):
    env, value = inputs()
    record = value["investigations"][0]
    decision = next(d for d in record["decisions"] if d["disposition"] == "suggestion")
    if mutation == "case":
        record["case_id"] = str(UUID(int=123))
    elif mutation == "revision":
        record["input_revision"] = "999"
    elif mutation == "config":
        record["configuration_fingerprint"] = "0" * 64
    elif mutation == "candidate":
        decision["target_id"] = str(UUID(int=123))
    elif mutation == "source":
        decision["source"] = "foreign"
    elif mutation == "citation":
        decision["evidence"][0]["text_raw"] = "invented approval"
    elif mutation == "inspection":
        record["tools"] = []
    elif mutation == "attribution":
        record["calls"][0]["requested_model"] = "foreign-model"
    else:
        tool = record["tools"][0 if mutation == "candidate_set" else 1]
        content = json.loads(tool["result_json"])
        if mutation == "candidate_set":
            content["candidate_ids"] = []
        else:
            content["values"]["supplier_name"] = "fabricated supplier"
        tool["result_json"] = canonical(content)
        tool["result_fingerprint"] = fingerprint(content)
    with pytest.raises(ValueError):
        validate(value, env)


def test_advice_never_replaces_authoritative_case_fields():
    env, value = inputs()
    original = copy.deepcopy(env.request.case_input)
    validate(value, env)
    assert env.request.case_input == original
    assert env.request.case_input["header"]["supplier_id"] == "ALIAS"


def test_recorded_provider_final_must_match_the_persisted_recommendation():
    env, value = inputs()
    record = value["investigations"][0]
    returned = json.loads(record["calls"][-1]["response_json"])
    returned["output"][0]["content"][0]["text"] = '{"decisions":[]}'
    record["calls"][-1]["response_json"] = canonical(returned)
    with pytest.raises(ValueError, match="matching_recorded_final_scope"):
        validate(value, env)


@pytest.mark.parametrize("mutation", [None, "alias_target", "provider_label"])
def test_labelled_provider_audit_replays_and_rejects_changed_mapping(mutation):
    root = Path(__file__).resolve().parents[1]
    root = root / "tests/integration"
    envelope = BusinessSubmissionV3.model_validate_json(
        (root / "matching-labelled-envelope.json").read_text()
    )
    value = json.loads((root / "matching-labelled-result.json").read_text())
    if mutation:
        call = value["investigations"][0]["calls"][-1]
        response = json.loads(call["response_json"])
        if mutation == "alias_target":
            key = next(iter(response["citation_labels"]))
            response["citation_labels"][key] = "0" * 64
        else:
            final = json.loads(response["provider_output"][0]["content"][0]["text"])
            next(d for d in final["decisions"] if d["disposition"] == "suggestion")[
                "citation_ids"
            ][0] = "C9999"
            response["provider_output"][0]["content"][0]["text"] = canonical(final)
        call["response_json"] = canonical(response)
    if mutation:
        with pytest.raises(ValueError):
            validate(value, envelope)
    else:
        assert validate(value, envelope).investigations[0].state == "suggested"


def test_labelled_missing_original_fields_use_only_visible_source_handles():
    root = Path(__file__).resolve().parent / "integration"
    env = BusinessSubmissionV3.model_validate_json(
        (root / "matching-labelled-insufficient-envelope.json").read_text()
    )
    value = json.loads(
        (root / "matching-labelled-insufficient-result.json").read_text()
    )
    result = validate(value, env)
    assert any(r.state == "abstained" for r in result.investigations)
