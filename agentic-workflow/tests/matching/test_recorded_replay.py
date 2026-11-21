"""Recorded provider output is validated without constructing a live broker."""

import asyncio
import json
from pathlib import Path

import pytest

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v3 import BusinessResultV3, BusinessSubmissionV3
from src.matching_session import RecordedInvestigator
from src.workflows.business_budget import ProcessingFailure
from src.workflows.business_pipeline import BusinessPipeline

ROOT = Path(__file__).resolve().parents[3] / "backend/tests/integration"


def inputs():
    req = BusinessSubmissionV3.model_validate_json(
        (ROOT / "matching-alias-envelope.json").read_text()
    )
    result = json.loads((ROOT / "matching-alias-result.json").read_text())
    return req, result


def test_recorded_pipeline_replay_never_invokes_the_provider(monkeypatch):
    from src.workflows.matching_provider import OpenAIMatchingTransport

    async def forbidden(*args, **kwargs):
        pytest.fail("provider called during recorded replay")

    monkeypatch.setattr(OpenAIMatchingTransport, "invoke", forbidden)
    req, value = inputs()
    recorded = BusinessResultV3.model_validate_json(canonical(value))
    result = asyncio.run(
        BusinessPipeline(
            investigator=RecordedInvestigator(
                recorded.investigations, recorded.provider_attempts
            )
        ).run(req)
    )
    assert result == recorded


@pytest.mark.parametrize(
    "kind",
    [
        "view",
        "configuration",
        "candidate",
        "tool_result",
        "citation",
        "final_output",
        "tool_arguments",
    ],
)
def test_recorded_tampering_fails_before_result_acceptance(kind):
    req, value = inputs()
    record = value["investigations"][0]
    if kind == "view":
        record["view_fingerprint"] = "0" * 64
    elif kind == "configuration":
        record["configuration_fingerprint"] = "0" * 64
    elif kind == "candidate":
        next(d for d in record["decisions"] if d["disposition"] == "suggestion")[
            "target_id"
        ] = "00000000-0000-0000-0000-000000000001"
    elif kind == "tool_result":
        tool = record["tools"][0]
        tool["result_json"] = "{}"
        tool["result_fingerprint"] = fingerprint({})
    elif kind == "citation":
        next(d for d in record["decisions"] if d["evidence"])["evidence"][0][
            "text_raw"
        ] = "invented"
    elif kind == "final_output":
        response = json.loads(record["calls"][-1]["response_json"])
        response["output"][0]["content"][0]["text"] = '{"decisions":[]}'
        record["calls"][-1]["response_json"] = canonical(response)
    else:
        record["tools"][0]["arguments"]["source_id"] = "foreign-case"
    recorded = BusinessResultV3.model_validate_json(canonical(value))
    with pytest.raises(ProcessingFailure):
        asyncio.run(
            BusinessPipeline(
                investigator=RecordedInvestigator(
                    recorded.investigations, recorded.provider_attempts
                )
            ).run(req)
        )


@pytest.mark.parametrize("mutation", [None, "alias_target", "provider_label"])
def test_labelled_provider_audit_replays_and_rejects_changed_mapping(mutation):
    root = Path(__file__).resolve().parents[2]
    root = root / "../backend/tests/integration"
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
    recorded = BusinessResultV3.model_validate_json(canonical(value))

    async def replay():
        return await BusinessPipeline(
            investigator=RecordedInvestigator(
                recorded.investigations, recorded.provider_attempts
            )
        ).run(envelope)

    if mutation:
        with pytest.raises((ValueError, ProcessingFailure)):
            asyncio.run(replay())
    else:
        assert asyncio.run(replay()) == recorded
