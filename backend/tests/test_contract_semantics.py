"""Intake document mapping and citation semantics; synthetic contract data only."""

import hashlib
import importlib.util
import json
import shutil
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.contracts.check import (
    check_release,
    check_semantic_examples,
    citation_outcome,
    mapping_outcome,
)
from src.contracts.compatibility import compare
from src.contracts.foundation import export_foundation, validate_component

CONTRACTS = Path(__file__).parents[1] / "contracts"
EXAMPLES = CONTRACTS / "examples"
RELEASES = CONTRACTS / "releases"
MAPPING = json.loads((EXAMPLES / "intake-mapping.json").read_text())["cases"]
CITATIONS = json.loads((EXAMPLES / "citations.json").read_text())["cases"]
U = "00000000-0000-4000-8000-0000000000{:02x}".format


@pytest.mark.parametrize("case", MAPPING, ids=lambda c: c["name"])
def test_mapping_case(case):
    assert mapping_outcome(case) == case["expected"]


@pytest.mark.parametrize("case", CITATIONS, ids=lambda c: c["name"])
def test_citation_case(case):
    assert citation_outcome(case) == case["expected"]


def test_examples_cover_planned_verification():
    names = {c["name"] for c in MAPPING} | {c["name"] for c in CITATIONS}
    for required in (
        "multi-file",
        "duplicate-file-names",
        "identical-bytes",
        "replay-identical-mapping",
        "reordered-retry-conflicts",
        "csv-first-data-row",
        "csv-header-record-for-data-value",
        "eml-header-whole-value",
        "eml-header-partial-value",
        "eml-repeated-header",
        "eml-body-canonical-lf",
    ):
        assert required in names
    assert {c["expected"] for c in MAPPING} >= {
        "length_mismatch",
        "duplicate_document_ids",
        "replay_mismatch",
    }


def test_working_examples_pass_release_semantics():
    check_semantic_examples(CONTRACTS)


def test_repeated_header_is_reported_not_selected():
    case = next(c for c in CITATIONS if c["name"] == "eml-repeated-header")
    # Either stored value would match a chosen slice; the checker must not choose.
    for _, value in case["source"]["headers"][1:]:
        alt = {**case, "text_raw": value[:12], "location": {**case["location"]}}
        assert citation_outcome(alt) == "repeated_header_ambiguous"


def test_duplicate_document_ids_rejected_by_model_and_schema():
    with pytest.raises(ValidationError):
        validate_component(
            "IntakeOccurrence", {"occurrence_id": U(1), "document_ids": [U(2), U(2)]}
        )
    validate_component(
        "IntakeOccurrence", {"occurrence_id": U(1), "document_ids": [U(2), U(3)]}
    )
    schema = export_foundation()["components"]["schemas"]["IntakeOccurrence"]
    assert schema["properties"]["document_ids"]["uniqueItems"] is True


def eml_reference(text, start, end, part="body", header_name=None):
    return {
        "occurrence_id": U(1),
        "document_id": U(2),
        "source_record_id": None,
        "source_record_key": None,
        "source_identifier": None,
        "content_hash": "0" * 64,
        "location": {
            "kind": "eml",
            "part": part,
            "header_name": header_name,
            "start": start,
            "end": end,
        },
        "text_raw": text,
        "text_normalized": None,
    }


def test_eml_text_raw_counts_code_points():
    text = "é" * 255 + "😀"  # 256 code points; more UTF-16 units and bytes
    validate_component("EvidenceReference", eml_reference(text, 0, 256))
    with pytest.raises(ValidationError):
        validate_component("EvidenceReference", eml_reference(text, 0, 257))
    validate_component("EvidenceReference", eml_reference("", 4, 4, "header", "To"))


def test_csv_reference_has_no_length_rule():
    reference = eml_reference("INV-007", 0, 7)
    reference["location"] = {"kind": "csv", "record": 2, "column": "invoice_number"}
    validate_component("EvidenceReference", reference)


def test_comparator_classification_is_recorded_for_assessment():
    previous = json.loads(
        (RELEASES / "1.2.0/business-foundation.openapi.json").read_text()
    )
    result = compare(previous, export_foundation())
    assert result == {
        "breaking": ["components/schemas/IntakeOccurrence"],
        "additive": [],
    }


@pytest.mark.parametrize("version", ["1.0.0", "1.0.1", "1.1.0", "1.2.0"])
def test_existing_releases_still_check(version):
    check_release(RELEASES / version)


def test_later_release_requires_semantic_examples(tmp_path):
    target = tmp_path / "2.0.0"
    shutil.copytree(RELEASES / "1.2.0", target)
    manifest = json.loads((target / "manifest.json").read_text())
    manifest["version"] = "2.0.0"
    (target / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Incomplete contract manifest"):
        check_release(target)


def load_publication_cli():
    path = Path(__file__).parents[2] / "scripts/contracts.py"
    spec = importlib.util.spec_from_file_location("contracts_cli", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def synthetic_major_release(root, plan):
    """A 1.2.0 copy relabeled as a major with the semantic examples and a plan."""
    source = root / "backend/contracts/releases/9.0.0"
    shutil.copytree(RELEASES / "1.2.0", source)
    manifest = json.loads((source / "manifest.json").read_text())
    manifest["version"] = "9.0.0"
    for name in ("intake-mapping.json", "citations.json"):
        shutil.copyfile(EXAMPLES / name, source / "examples" / name)
        manifest["artifacts"]["examples/" + name] = {
            "owner": "application-api",
            "sha256": hashlib.sha256(
                (source / "examples" / name).read_bytes()
            ).hexdigest(),
            "status": "planned",
        }
    (source / "migration-plan.md").write_text(plan)
    manifest["migration_plan_sha256"] = hashlib.sha256(plan.encode()).hexdigest()
    (source / "manifest.json").write_text(json.dumps(manifest))
    for folder in ("agentic-workflow", "frontend"):
        (root / folder / "contracts").mkdir(parents=True)
    return source


def test_consumer_sync_carries_migration_plan(tmp_path, monkeypatch):
    cli = load_publication_cli()
    synthetic_major_release(tmp_path, "synthetic plan\n")
    monkeypatch.setattr(cli, "ROOT", tmp_path)
    monkeypatch.setattr(cli, "RELEASES", tmp_path / "backend/contracts/releases")
    cli.sync_consumers("9.0.0")
    for folder in ("agentic-workflow", "frontend"):
        target = tmp_path / folder / "contracts/releases/9.0.0"
        assert (target / "migration-plan.md").read_text() == "synthetic plan\n"
        check_release(target, require_workflow=folder != "frontend")
        (target / "migration-plan.md").write_text("edited\n")
        with pytest.raises(ValueError, match="Migration plan drift"):
            check_release(target, require_workflow=folder != "frontend")
