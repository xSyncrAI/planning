"""Independent workflow release consumption; no application Python imports."""

import hashlib
import json
from pathlib import Path

from jsonschema import Draft202012Validator, FormatChecker

from src.contracts.export import export

SERVICE = Path(__file__).resolve().parents[2]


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
    if set(manifest["artifacts"]) != required or manifest["version"] != version:
        raise ValueError("Incomplete workflow release manifest")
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
    # Compare independent diagnostic models with the released consumer shape.
    application = json.loads((path / "application.openapi.json").read_text())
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
