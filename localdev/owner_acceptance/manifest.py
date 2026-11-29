"""Frozen, explicit story-to-assertion inventory for 069."""

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MANIFEST = Path(__file__).with_name("coverage.json")
CLASSES = {
    "real-service",
    "seeded-service",
    "offline-provider",
    "synthetic-api",
    "regression",
}


def load(path=MANIFEST, backlog=None):
    data = json.loads(path.read_text())
    if backlog is None:
        backlog = json.loads(
            (ROOT / "docs/delivery/xSyncrAI-MVP1-Backlog.json").read_text()
        )
    story = next(s for s in backlog["stories"] if s["id"] == "xSyncrAI-069")
    if data.get("version") != "owner-acceptance-v1":
        raise ValueError("Unsupported coverage version")
    rows = data["stories"]
    if len(rows) != len({s["id"] for s in rows}):
        raise ValueError("Duplicate story coverage")
    if {s["id"] for s in rows} != set(story["depends_on"]):
        raise ValueError("Coverage must exactly match 069 dependencies")
    if "xSyncrAI-064" in story["depends_on"]:
        raise ValueError("064 must remain independent")
    assertions = data["assertions"]
    for row in rows:
        if not row["assertions"] or not (ROOT / row["owner"]).is_file():
            raise ValueError("Missing assertion or owner")
        for key in row["assertions"]:
            if key not in assertions:
                raise ValueError("Unknown assertion")
    for key, value in assertions.items():
        if value["stage"] not in STAGES or value["evidence_class"] not in CLASSES:
            raise ValueError("Invalid assertion classification")
        if not value["runner"] or not value["observations"]:
            raise ValueError("Unspecified assertion")
        if not any(key in row["assertions"] for row in rows):
            raise ValueError("Unowned assertion")
    return data


STAGES = tuple(f"A{i:02}" for i in range(1, 11))
