"""Independent workflow checks detect stale local artifacts."""

import hashlib
import json
import shutil
from pathlib import Path

import pytest

from src.contracts import check


def test_independent_release_and_stale_copy(tmp_path, monkeypatch):
    source = Path(__file__).parents[1] / "contracts"
    shutil.copytree(source, tmp_path / "contracts")
    monkeypatch.setattr(check, "SERVICE", tmp_path)
    check.main()
    version = (tmp_path / "contracts/CURRENT").read_text().strip()
    path = tmp_path / "contracts/releases" / version / "application.openapi.json"
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="application.openapi.json"):
        check.main()


def relabel(tmp_path, version):
    """Copy the current consumer release under another version label."""
    source = Path(__file__).parents[1] / "contracts"
    current = (source / "CURRENT").read_text().strip()
    target = tmp_path / "contracts/releases" / version
    shutil.copytree(source / "releases" / current, target)
    (tmp_path / "contracts/CURRENT").write_text(version + "\n")
    manifest = json.loads((target / "manifest.json").read_text())
    manifest["version"] = version
    return target, manifest


def save(target, manifest):
    (target / "manifest.json").write_text(json.dumps(manifest))


def add_artifact(target, manifest, name, content):
    (target / name).write_text(content)
    digest = hashlib.sha256(content.encode()).hexdigest()
    manifest["artifacts"][name] = {"sha256": digest}


def test_semantic_examples_required_from_2_0_0(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "SERVICE", tmp_path)
    target, manifest = relabel(tmp_path, "2.0.0")
    for name in ("examples/intake-mapping.json", "examples/citations.json"):
        manifest["artifacts"].pop(name, None)
    save(target, manifest)
    with pytest.raises(ValueError, match="Incomplete workflow release manifest"):
        check.main()
    add_artifact(target, manifest, "examples/intake-mapping.json", '{"cases": []}\n')
    add_artifact(target, manifest, "examples/citations.json", '{"cases": []}\n')
    save(target, manifest)
    check.main()
    (target / "migration-plan.md").write_text("plan\n")
    manifest["migration_plan_sha256"] = hashlib.sha256(b"plan\n").hexdigest()
    save(target, manifest)
    check.main()
    (target / "migration-plan.md").write_text("edited\n")
    with pytest.raises(ValueError, match="Consumer migration plan drift"):
        check.main()


def test_earlier_release_rejects_unexpected_examples(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "SERVICE", tmp_path)
    target, manifest = relabel(tmp_path, "1.2.0")
    add_artifact(target, manifest, "examples/citations.json", '{"cases": []}\n')
    save(target, manifest)
    with pytest.raises(ValueError, match="Incomplete workflow release manifest"):
        check.main()
