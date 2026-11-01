"""Local release validation; check mode never modifies artifacts."""

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from src.contracts.export import export
from src.contracts.foundation import MODEL_MAP, export_foundation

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
