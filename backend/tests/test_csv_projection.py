"""Independent app policy accepts actual source-replayed workflow output."""

import json
import subprocess
from pathlib import Path
from uuid import uuid4

import pytest

from src.business_policy import outcome, validate
from src.contracts.business_transport import canonical, fingerprint
from src.contracts.large_csv import BatchOutcome, BatchSnapshot, CsvCaseEnvelope
from src.csv_projection import project


@pytest.fixture(scope="module")
def produced():
    workflow = Path(__file__).resolve().parents[2] / "agentic-workflow"
    raw = subprocess.check_output(
        [
            str(workflow / ".venv/bin/python"),
            "-m",
            "tests.large_csv.export_consumer_fixture",
            "4",
        ],
        cwd=workflow,
        text=True,
    )
    value = json.loads(raw)
    return (
        BatchSnapshot.model_validate_json(canonical(value["parent"])),
        BatchOutcome.model_validate_json(canonical(value["outcome"])),
    )


def test_case_reference_and_complete_global_projection(produced):
    parent, result = produced
    for req in parent.requests:
        envelope = CsvCaseEnvelope(
            parent_fingerprint=fingerprint(parent), request_id=req.request_id
        ).bind(parent)
        assert len(canonical(envelope)) < 256
        projected = project(result, envelope)
        assert len(projected.case_findings) == 4
        assert len(projected.investigations) == 4
        assert validate(projected, envelope) == projected
        assert outcome(projected, envelope) == "auto_cleared"
        assert envelope.model_dump().keys() == {
            "transport_version",
            "parent_fingerprint",
            "request_id",
        }


def test_parent_and_citation_corruption_are_refused(produced):
    parent, result = produced
    envelope = CsvCaseEnvelope(
        parent_fingerprint=fingerprint(parent), request_id=parent.requests[0].request_id
    ).bind(parent)
    with pytest.raises(ValueError, match="csv_case_parent_mismatch"):
        CsvCaseEnvelope(
            parent_fingerprint="f" * 64, request_id=parent.requests[0].request_id
        ).bind(parent)
    value = project(result, envelope).model_dump(mode="json")
    node = next(p for p in value["provenance"] if p["kind"] == "source")
    node["citation"]["document_id"] = str(uuid4())
    with pytest.raises(ValueError, match="foreign_business_result_citation"):
        validate(value, envelope)
    value = project(result, envelope).model_dump(mode="json")
    value["investigations"].pop()
    with pytest.raises(ValueError, match="matching_incomplete_registry"):
        validate(value, envelope)


def test_history_replays_the_retained_parent_with_explicit_csv_versions(produced):
    from src.case_history import validated

    parent, result = produced
    envelope = CsvCaseEnvelope(
        parent_fingerprint=fingerprint(parent), request_id=parent.requests[0].request_id
    ).bind(parent)
    projected = project(result, envelope)
    restored, accepted = validated(
        dict(
            envelope=envelope.model_dump(mode="json"),
            csv_parent=parent.model_dump(mode="json"),
            payload=projected.model_dump(mode="json"),
        )
    )
    assert restored.request.request_id == envelope.request_id
    assert accepted == projected
