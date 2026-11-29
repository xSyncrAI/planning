"""Independent workflow release consumption; no application Python imports."""

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from src.contracts.export import export

SERVICE = Path(__file__).resolve().parents[2]
# Releases from 2.0.0 carry intake-mapping and citation examples.
SEMANTIC_EXAMPLES = {"examples/intake-mapping.json", "examples/citations.json"}
SEMANTIC_EXAMPLES_SINCE = (2, 0, 0)


def main():
    version = (SERVICE / "contracts/CURRENT").read_text().strip()
    path = SERVICE / "contracts/releases" / version
    manifest = json.loads((path / "manifest.json").read_text())
    required = {
        "application.openapi.json",
        "workflow.openapi.json",
        "business-foundation.openapi.json",
        "examples/components.json",
        "examples/retries.json",
    }
    if tuple(map(int, version.split("."))) >= SEMANTIC_EXAMPLES_SINCE:
        required |= SEMANTIC_EXAMPLES
    if tuple(map(int, version.split("."))) >= (7, 4, 0):
        required.add("examples/case-corrections.json")
    if tuple(map(int, version.split("."))) >= (9, 2, 0):
        required.add("examples/summary.json")
    if tuple(map(int, version.split("."))) >= (18, 1, 0):
        required.add("examples/case-decisions.json")
    if tuple(map(int, version.split("."))) >= (18, 2, 0):
        required.add("examples/history.json")
    if tuple(map(int, version.split("."))) >= (10, 0, 0):
        required.add("examples/matching.json")
    if tuple(map(int, version.split("."))) >= (21, 0, 0):
        required.add("examples/check-outcomes.json")
    if tuple(map(int, version.split("."))) >= (21, 1, 0):
        required.add("examples/link-discovery.json")
    if tuple(map(int, version.split("."))) >= (22, 0, 1):
        required.add("examples/review-projection.json")
    if tuple(map(int, version.split("."))) >= (24, 0, 0):
        required.add("examples/evaluation.json")
    if set(manifest["artifacts"]) != required or manifest["version"] != version:
        raise ValueError("Incomplete workflow release manifest")
    if manifest.get("migration_plan_sha256") and (
        hashlib.sha256((path / "migration-plan.md").read_bytes()).hexdigest()
        != manifest["migration_plan_sha256"]
    ):
        raise ValueError("Consumer migration plan drift")
    for filename, record in manifest["artifacts"].items():
        if Path(filename).is_absolute() or ".." in Path(filename).parts:
            raise ValueError("Invalid artifact path")
        if (
            hashlib.sha256((path / filename).read_bytes()).hexdigest()
            != record["sha256"]
        ):
            raise ValueError("Consumer digest drift: " + filename)
    if json.loads((path / "workflow.openapi.json").read_text()) != export():
        raise ValueError("Workflow OpenAPI drift")
    foundation = json.loads((path / "business-foundation.openapi.json").read_text())
    if foundation["paths"] or foundation["x-contract-status"] != "planned":
        raise ValueError("Foundation falsely advertises delivered endpoints")
    for example in json.loads((path / "examples/components.json").read_text()):
        schema = {
            "$ref": "#/components/schemas/" + example["component"],
            "components": foundation["components"],
        }
        valid = Draft202012Validator(schema, format_checker=FormatChecker()).is_valid(
            example["value"]
        )
        if valid != example["schema_valid"]:
            raise ValueError("Consumer schema example mismatch: " + example["name"])
    if "examples/matching.json" in required:
        from src.contracts.business_v3 import BusinessResultV3, BusinessSubmissionV3

        models = {
            "BusinessSubmissionV3": BusinessSubmissionV3,
            "BusinessResultV3": BusinessResultV3,
        }
        for example in json.loads((path / "examples/matching.json").read_text()):
            document = json.loads((path / example["document"]).read_text())
            validator = Draft202012Validator(
                {
                    "$ref": "#/components/schemas/" + example["component"],
                    "components": document["components"],
                },
                format_checker=FormatChecker(),
            )
            if validator.is_valid(example["value"]) != example["schema_valid"]:
                raise ValueError("Matching consumer wire example mismatch")
            if example["component"] in models:
                try:
                    models[example["component"]].model_validate_json(
                        json.dumps(example["value"])
                    )
                    valid = True
                except ValueError:
                    valid = False
                if valid != example["valid"]:
                    raise ValueError("Matching consumer semantic example mismatch")
    # Compare independent diagnostic models with the released consumer shape.
    application = json.loads((path / "application.openapi.json").read_text())
    if "examples/case-corrections.json" in required:
        base = "/api/v1/organizations/{organization_id}/cases/{case_id}/corrections"
        command = application["paths"][base]["post"]["requestBody"]["content"][
            "application/json"
        ]["schema"]
        schemas = {
            "request": command,
            "receipt": {"$ref": "#/components/schemas/CorrectionReceipt"},
            "error": {"$ref": "#/components/schemas/CorrectionErrorEnvelope"},
        }
        for example in json.loads(
            (path / "examples/case-corrections.json").read_text()
        ):
            schema = {
                **schemas[example["kind"]],
                "components": application["components"],
            }
            valid = Draft202012Validator(
                schema, format_checker=FormatChecker()
            ).is_valid(example["value"])
            if valid != example["schema_valid"]:
                raise ValueError("Correction wire example mismatch: " + example["name"])
    if "examples/summary.json" in required:
        for example in json.loads((path / "examples/summary.json").read_text()):
            schema = {
                "$ref": "#/components/schemas/" + example["component"],
                "components": application["components"],
            }
            valid = Draft202012Validator(
                schema, format_checker=FormatChecker()
            ).is_valid(example["value"])
            if valid != example["schema_valid"]:
                raise ValueError("Summary wire example mismatch: " + example["name"])
    if "examples/link-discovery.json" in manifest["artifacts"]:
        for example in json.loads((path / "examples/link-discovery.json").read_text()):
            schema = {
                "$ref": "#/components/schemas/" + example["component"],
                "components": application["components"],
            }
            if (
                Draft202012Validator(schema, format_checker=FormatChecker()).is_valid(
                    example["value"]
                )
                != example["schema_valid"]
            ):
                raise ValueError("Discovery wire example mismatch: " + example["name"])

    if "examples/history.json" in required:
        for example in json.loads((path / "examples/history.json").read_text()):
            schema = {
                "$ref": "#/components/schemas/" + example["component"],
                "components": application["components"],
            }
            valid = Draft202012Validator(
                schema, format_checker=FormatChecker()
            ).is_valid(example["value"])
            if valid != example["schema_valid"]:
                raise ValueError("History wire example mismatch: " + example["name"])
    for name, title in (
        ("review-projection", "Review projection"),
        ("evaluation", "Evaluation"),
    ):
        filename = "examples/" + name + ".json"
        if filename not in required:
            continue
        for example in json.loads((path / filename).read_text()):
            schema = {
                "$ref": "#/components/schemas/" + example["component"],
                "components": application["components"],
            }
            valid = Draft202012Validator(
                schema, format_checker=FormatChecker()
            ).is_valid(example["value"])
            if valid != example.get("schema_valid", True):
                raise ValueError(title + " wire example mismatch: " + example["name"])
    mine = export()["components"]["schemas"]
    theirs = application["components"]["schemas"]
    for name in ("DemoRequest", "DemoResult"):
        if mine[name] != theirs[name]:
            raise ValueError(
                "Application/workflow diagnostic contract mismatch: " + name
            )
    print("PASS workflow contracts: independent exporter, digests and schema examples")


if __name__ == "__main__":
    main()
