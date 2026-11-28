"""Local release validation; check mode never modifies artifacts."""

import csv
import hashlib
import io
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from src.contracts.export import export
from src.contracts.foundation import (
    MODEL_MAP,
    EvidenceReference,
    IntakeOccurrence,
    export_foundation,
)

SEMANTIC_EXAMPLES = ("examples/intake-mapping.json", "examples/citations.json")
SEMANTIC_EXAMPLES_SINCE = (2, 0, 0)

SERVICE = Path(__file__).resolve().parents[2]


def canonical(value):
    return (
        json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n"
    ).encode()


def retry_outcome(case):
    """Contract truth-table assertions only; no persistence or authorization service."""
    if case["kind"] == "intake":
        if not case["same_scope"] or not case["same_key"]:
            return "new_occurrence"
        return "replay" if case["same_payload"] else "idempotency_conflict"
    if case["kind"] == "workflow":
        if not case["same_request_id"]:
            return "new_request"
        return "replay" if case["same_payload"] else "idempotency_conflict"
    if case["kind"] != "decision":
        raise ValueError("Unknown retry assertion kind")
    if not case["authorized"]:
        return "forbidden"
    if case["same_key"]:
        return "replay" if case["same_payload"] else "idempotency_conflict"
    return "new_decision" if case["expected_version_matches"] else "version_conflict"


def mapping_outcome(case):
    """Ordered intake mapping assertions; no persistence or upload service."""
    response = case["response"]
    ids = response["document_ids"]
    if len(set(ids)) != len(ids):
        return "duplicate_document_ids"
    IntakeOccurrence.model_validate(response)
    if len(ids) != len(case["submitted"]):
        return "length_mismatch"
    retry = case.get("retry")
    if retry is None:
        return "mapped"
    if retry["submitted"] != case["submitted"]:
        return (
            "idempotency_conflict" if retry["response"] is None else "replay_mismatch"
        )
    return "replay" if retry["response"] == response else "replay_mismatch"


def citation_outcome(case):
    """Resolve a citation against its synthetic source and compare cited text."""
    location, source = case["location"], case["source"]
    reference = {
        "occurrence_id": "00000000-0000-4000-8000-000000000001",
        "document_id": "00000000-0000-4000-8000-000000000002",
        "source_record_id": None,
        "source_record_key": None,
        "source_identifier": None,
        "content_hash": "0" * 64,
        "location": location,
        "text_raw": case["text_raw"],
        "text_normalized": None,
    }
    try:
        EvidenceReference.model_validate(reference)
    except ValueError:
        return "invalid_reference"
    if source["kind"] != location["kind"]:
        return "invalid_reference"
    if location["kind"] == "csv":
        records = list(csv.reader(io.StringIO(source["text"], newline="")))
        if location["record"] > len(records):
            return "record_not_found"
        header, row = records[0], records[location["record"] - 1]
        if header.count(location["column"]) != 1:
            return "column_not_found"
        index = header.index(location["column"])
        if index >= len(row):
            return "column_not_found"
        cited = row[index]
    else:
        if location["part"] == "header":
            name = location["header_name"].lower()
            values = [v for n, v in source["headers"] if n.lower() == name]
            if not values:
                return "header_not_found"
            if len(values) > 1:
                return "repeated_header_ambiguous"
            value = values[0]
        else:
            value = source["body"].replace("\r\n", "\n").replace("\r", "\n")
        if location["end"] > len(value):
            return "offset_out_of_range"
        cited = value[location["start"] : location["end"]]
    return "supported" if cited == case["text_raw"] else "text_mismatch"


def check_semantic_examples(path):
    mapping = json.loads((path / "examples/intake-mapping.json").read_text())
    for case in mapping["cases"]:
        if mapping_outcome(case) != case["expected"]:
            raise ValueError("Intake mapping assertion mismatch: " + case["name"])
    for case in json.loads((path / "examples/citations.json").read_text())["cases"]:
        if citation_outcome(case) != case["expected"]:
            raise ValueError("Citation assertion mismatch: " + case["name"])


def check_correction_examples(path, *, semantic=True):
    from src.apis.case_corrections import CorrectionErrorEnvelope
    from src.correction_models import CorrectionCommand, CorrectionReceipt

    models = {
        "request": CorrectionCommand,
        "receipt": CorrectionReceipt,
        "error": CorrectionErrorEnvelope,
    }
    for example in json.loads((path / "examples/case-corrections.json").read_text()):
        model = models[example["kind"]]
        validator = Draft202012Validator(
            model.model_json_schema(), format_checker=FormatChecker()
        )
        if validator.is_valid(example["value"]) != example["schema_valid"]:
            raise ValueError("Correction schema example mismatch: " + example["name"])
        if semantic:
            try:
                model.model_validate_json(json.dumps(example["value"]))
                valid = True
            except ValueError:
                valid = False
            if valid != example["valid"]:
                raise ValueError("Correction example mismatch: " + example["name"])


def check_summary_examples(path):
    """Validate summary examples against the released application schema."""
    document = json.loads((path / "application.openapi.json").read_text())
    for example in json.loads((path / "examples/summary.json").read_text()):
        schema = {
            "$ref": "#/components/schemas/" + example["component"],
            "components": document["components"],
        }
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        if validator.is_valid(example["value"]) != example["schema_valid"]:
            raise ValueError("Summary example mismatch: " + example["name"])


def check_matching_examples(path):
    from src.case_models import MatchingAssistancePage
    from src.contracts.business_v3 import BusinessResultV3, BusinessSubmissionV3

    models = {
        "BusinessSubmissionV3": BusinessSubmissionV3,
        "BusinessResultV3": BusinessResultV3,
        "MatchingAssistancePage": MatchingAssistancePage,
    }
    for example in json.loads((path / "examples/matching.json").read_text()):
        document = path / example["document"]
        if document.exists():
            schemas = json.loads(document.read_text())["components"]
            validator = Draft202012Validator(
                {
                    "$ref": "#/components/schemas/" + example["component"],
                    "components": schemas,
                },
                format_checker=FormatChecker(),
            )
            if validator.is_valid(example["value"]) != example["schema_valid"]:
                raise ValueError("Matching wire example mismatch: " + example["name"])
        try:
            models[example["component"]].model_validate_json(
                json.dumps(example["value"])
            )
            valid = True
        except ValueError:
            valid = False
        if valid != example["valid"]:
            raise ValueError("Matching semantic example mismatch: " + example["name"])


def check_history_examples(path, name="history"):
    document = json.loads((path / "application.openapi.json").read_text())
    for example in json.loads((path / f"examples/{name}.json").read_text()):
        schema = {
            "$ref": "#/components/schemas/" + example["component"],
            "components": document["components"],
        }
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        if validator.is_valid(example["value"]) != example["schema_valid"]:
            raise ValueError("History wire example mismatch: " + example["name"])


def check_release(path, *, semantic=True, require_workflow=True):
    manifest = json.loads((path / "manifest.json").read_text())
    required = {
        "application.openapi.json",
        "business-foundation.openapi.json",
        "examples/components.json",
        "examples/retries.json",
    }
    if require_workflow:
        required.add("workflow.openapi.json")
    from src.contracts.compatibility import version_tuple

    if version_tuple(manifest["version"]) >= SEMANTIC_EXAMPLES_SINCE:
        required.update(SEMANTIC_EXAMPLES)
    if version_tuple(manifest["version"]) >= (9, 2, 0):
        required.add("examples/summary.json")
    if version_tuple(manifest["version"]) >= (18, 2, 0):
        required.add("examples/history.json")
    if version_tuple(manifest["version"]) >= (10, 0, 0):
        required.add("examples/matching.json")
    if version_tuple(manifest["version"]) >= (21, 1, 0):
        required.add("examples/link-discovery.json")
    if not required.issubset(manifest["artifacts"]):
        raise ValueError("Incomplete contract manifest")
    if manifest["version"] != path.name:
        raise ValueError("Manifest version does not match release directory")
    for filename, record in manifest["artifacts"].items():
        if Path(filename).is_absolute() or ".." in Path(filename).parts:
            raise ValueError("Invalid artifact path")
        if (
            hashlib.sha256((path / filename).read_bytes()).hexdigest()
            != record["sha256"]
        ):
            raise ValueError(f"Contract digest mismatch: {filename}")
    # All references must resolve, including components not reached by examples.
    from src.contracts.compatibility import normalize

    for filename in manifest["artifacts"]:
        if filename.endswith(".openapi.json"):
            document = json.loads((path / filename).read_text())
            normalize(document, document)
    if manifest.get("migration_plan_sha256"):
        if (
            hashlib.sha256((path / "migration-plan.md").read_bytes()).hexdigest()
            != manifest["migration_plan_sha256"]
        ):
            raise ValueError("Migration plan drift")
    foundation = json.loads((path / "business-foundation.openapi.json").read_text())
    if foundation["paths"] or foundation["x-contract-status"] != "planned":
        raise ValueError("Foundation must not advertise delivered paths")
    # Validate each referenced component, including discriminated source locations.
    for name in foundation["components"]["schemas"]:
        schema = {
            "$ref": "#/components/schemas/" + name,
            "components": foundation["components"],
        }
        Draft202012Validator.check_schema(schema)
    examples = json.loads((path / "examples/components.json").read_text())
    for example in examples:
        schema = {
            "$ref": "#/components/schemas/" + example["component"],
            "components": foundation["components"],
        }
        validator = Draft202012Validator(schema, format_checker=FormatChecker())
        if validator.is_valid(example["value"]) != example["schema_valid"]:
            raise ValueError("Schema example mismatch: " + example["name"])
        if semantic:
            try:
                MODEL_MAP[example["component"]].model_validate(example["value"])
                valid = True
            except ValueError:
                valid = False
            if valid != example["valid"]:
                raise ValueError("Semantic example mismatch: " + example["name"])
    for case in json.loads((path / "examples/retries.json").read_text()):
        if retry_outcome(case) != case["expected"]:
            raise ValueError("Retry assertion mismatch: " + case["name"])
    if set(SEMANTIC_EXAMPLES).issubset(manifest["artifacts"]):
        check_semantic_examples(path)
    if "examples/case-corrections.json" in manifest["artifacts"]:
        check_correction_examples(path, semantic=semantic)
    if "examples/summary.json" in manifest["artifacts"]:
        check_summary_examples(path)
    if "examples/matching.json" in manifest["artifacts"]:
        check_matching_examples(path)
    if "examples/history.json" in manifest["artifacts"]:
        check_history_examples(path)
    if "examples/link-discovery.json" in manifest["artifacts"]:
        check_history_examples(path, "link-discovery")
    if "examples/check-outcomes.json" in manifest["artifacts"]:
        from src.case_models import CheckOutcomesPage

        for example in json.loads((path / "examples/check-outcomes.json").read_text()):
            if semantic:
                CheckOutcomesPage.model_validate(example["value"])
            document = json.loads((path / "application.openapi.json").read_text())
            schema = {
                "$ref": "#/components/schemas/CheckOutcomesPage",
                "components": document["components"],
            }
            Draft202012Validator(schema, format_checker=FormatChecker()).validate(
                example["value"]
            )

    if "examples/review-projection.json" in manifest["artifacts"]:
        from src.case_models import QueueResult, ReviewContext

        document = json.loads((path / "application.openapi.json").read_text())
        for example in json.loads(
            (path / "examples/review-projection.json").read_text()
        ):
            if semantic:
                {"QueueResult": QueueResult, "ReviewContext": ReviewContext}[
                    example["component"]
                ].model_validate(example["value"])
            schema = {
                "$ref": "#/components/schemas/" + example["component"],
                "components": document["components"],
            }
            Draft202012Validator(schema, format_checker=FormatChecker()).validate(
                example["value"]
            )

    if "examples/evaluation.json" in manifest["artifacts"]:
        from src.evaluation import Published, Runs
        from src.summary_models import Evaluation

        document = json.loads((path / "application.openapi.json").read_text())
        models = {"Published": Published, "Runs": Runs, "Evaluation": Evaluation}
        for example in json.loads((path / "examples/evaluation.json").read_text()):
            if semantic:
                models[example["component"]].model_validate(example["value"])
            Draft202012Validator(
                {
                    "$ref": "#/components/schemas/" + example["component"],
                    "components": document["components"],
                },
                format_checker=FormatChecker(),
            ).validate(example["value"])

    return manifest


def main():
    version = (SERVICE / "contracts/CURRENT").read_text().strip()
    path = SERVICE / "contracts/releases" / version
    check_release(path)
    if json.loads((path / "application.openapi.json").read_text()) != export():
        raise ValueError(
            "Application OpenAPI drift; explicitly release reviewed changes"
        )
    foundation = export_foundation()
    foundation["info"]["version"] = version
    if (
        json.loads((path / "business-foundation.openapi.json").read_text())
        != foundation
    ):
        raise ValueError("Foundation schema drift; explicitly release reviewed changes")
    print(
        "PASS application contracts: live snapshot, digests, schemas "
        "and semantic examples"
    )


if __name__ == "__main__":
    main()
