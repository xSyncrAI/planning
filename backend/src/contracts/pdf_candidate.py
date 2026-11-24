"""Export/check planned PDF schemas without advertising runtime availability."""

import hashlib
import json
from pathlib import Path

from src.contracts.business_transport import canonical
from src.contracts.business_v4 import (
    BusinessCapabilityV4,
    BusinessResultV4,
    BusinessStatusV4,
    BusinessSubmissionV4,
    DocumentExtraction,
)

MODELS = (
    BusinessSubmissionV4,
    BusinessResultV4,
    BusinessStatusV4,
    BusinessCapabilityV4,
    DocumentExtraction,
)
ROOT = Path(__file__).resolve().parents[2]


def export():
    return {
        "version": "pdf-v4-2",
        "status": "planned",
        "schemas": {model.__name__: model.model_json_schema() for model in MODELS},
    }


def check():
    for folder in sorted((ROOT / "contracts/candidates").glob("pdf-v4-*")):
        raw = (folder / "schemas.json").read_bytes()
        manifest = json.loads((folder / "manifest.json").read_text())
        if manifest != {
            "version": folder.name,
            "status": "planned",
            "schemas_sha256": hashlib.sha256(raw).hexdigest(),
        }:
            raise ValueError("PDF candidate digest mismatch")
        if folder.name == export()["version"] and raw != canonical(export()).encode():
            raise ValueError("PDF candidate drift; publish a new immutable candidate")


if __name__ == "__main__":
    print(canonical(export()))
