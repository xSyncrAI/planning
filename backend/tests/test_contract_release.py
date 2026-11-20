"""Release checks detect consumer drift without blessing or rewriting snapshots."""

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from src.contracts.check import check_release

SOURCE = Path(__file__).parents[1] / "contracts/releases/1.0.0"


def test_check_does_not_modify_release():
    before = {
        p.relative_to(SOURCE): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in SOURCE.rglob("*")
        if p.is_file()
    }
    check_release(SOURCE)
    after = {
        p.relative_to(SOURCE): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in SOURCE.rglob("*")
        if p.is_file()
    }
    assert before == after


def test_stale_copy_fails_with_artifact_name(tmp_path):
    path = tmp_path / "1.0.0"
    shutil.copytree(SOURCE, path)
    artifact = path / "application.openapi.json"
    artifact.write_text(artifact.read_text() + " ")
    with pytest.raises(ValueError, match="application.openapi.json"):
        check_release(path)


def test_missing_manifest_entry_cannot_hide_unchecked_artifact(tmp_path):
    path = tmp_path / "1.0.0"
    shutil.copytree(SOURCE, path)
    manifest = json.loads((path / "manifest.json").read_text())
    manifest["artifacts"].pop("examples/components.json")
    (path / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Incomplete"):
        check_release(path)


def test_summary_examples_are_required_and_checked(tmp_path):
    source = Path(__file__).parents[1] / "contracts"
    version = (source / "CURRENT").read_text().strip()
    target = tmp_path / version
    shutil.copytree(source / "releases" / version, target)
    manifest = json.loads((target / "manifest.json").read_text())
    name = "examples/summary.json"
    record = manifest["artifacts"].pop(name)
    (target / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Incomplete"):
        check_release(target)
    manifest["artifacts"][name] = record
    examples = json.loads((target / name).read_text())
    examples[0]["value"]["cases"]["total"] = "-1"
    data = json.dumps(examples)
    (target / name).write_text(data)
    manifest["artifacts"][name]["sha256"] = hashlib.sha256(data.encode()).hexdigest()
    (target / "manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match="Summary example mismatch"):
        check_release(target)
