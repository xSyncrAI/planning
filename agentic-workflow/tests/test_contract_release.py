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
    if tuple(map(int, version.split("."))) < (7, 4, 0):
        manifest["artifacts"].pop("examples/case-corrections.json", None)
        (target / "examples/case-corrections.json").unlink(missing_ok=True)
    if tuple(map(int, version.split("."))) < (9, 2, 0):
        manifest["artifacts"].pop("examples/summary.json", None)
        (target / "examples/summary.json").unlink(missing_ok=True)
    if tuple(map(int, version.split("."))) < (10, 0, 0):
        manifest["artifacts"].pop("examples/matching.json", None)
        (target / "examples/matching.json").unlink(missing_ok=True)
    if tuple(map(int, version.split("."))) < (18, 2, 0):
        manifest["artifacts"].pop("examples/history.json", None)
        (target / "examples/history.json").unlink(missing_ok=True)
    if tuple(map(int, version.split("."))) < (18, 1, 0):
        manifest["artifacts"].pop("examples/case-decisions.json", None)
        (target / "examples/case-decisions.json").unlink(missing_ok=True)
    for since, name in [
        ((21, 0, 0), "check-outcomes"),
        ((21, 1, 0), "link-discovery"),
        ((22, 0, 1), "review-projection"),
        ((24, 0, 0), "evaluation"),
    ]:
        if tuple(map(int, version.split("."))) < since:
            manifest["artifacts"].pop(f"examples/{name}.json", None)
            (target / f"examples/{name}.json").unlink(missing_ok=True)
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


def test_correction_examples_required_and_checked(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "SERVICE", tmp_path)
    target, manifest = relabel(tmp_path, "7.4.0")
    name = "examples/case-corrections.json"
    record = manifest["artifacts"].pop(name)
    save(target, manifest)
    with pytest.raises(ValueError, match="Incomplete workflow release manifest"):
        check.main()
    manifest["artifacts"][name] = record
    examples = json.loads((target / name).read_text())
    next(x for x in examples if x["kind"] == "receipt")["value"]["case_version"] = "0"
    add_artifact(target, manifest, name, json.dumps(examples))
    save(target, manifest)
    with pytest.raises(ValueError, match="Correction wire example mismatch"):
        check.main()


def test_summary_examples_required_and_checked(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "SERVICE", tmp_path)
    target, manifest = relabel(tmp_path, "9.2.0")
    name = "examples/summary.json"
    record = manifest["artifacts"].pop(name)
    save(target, manifest)
    with pytest.raises(ValueError, match="Incomplete workflow release manifest"):
        check.main()
    manifest["artifacts"][name] = record
    examples = json.loads((target / name).read_text())
    examples[0]["value"]["cases"]["total"] = "-1"
    add_artifact(target, manifest, name, json.dumps(examples))
    save(target, manifest)
    with pytest.raises(ValueError, match="Summary wire example mismatch"):
        check.main()


def test_matching_examples_required_and_checked(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "SERVICE", tmp_path)
    target, manifest = relabel(tmp_path, "10.0.0")
    name = "examples/matching.json"
    record = manifest["artifacts"].pop(name)
    save(target, manifest)
    with pytest.raises(ValueError, match="Incomplete workflow release manifest"):
        check.main()
    manifest["artifacts"][name] = record
    examples = json.loads((target / name).read_text())
    next(e for e in examples if e["component"] == "BusinessResultV3")["value"][
        "provider_attempts"
    ] = 25
    add_artifact(target, manifest, name, json.dumps(examples))
    save(target, manifest)
    with pytest.raises(ValueError, match="Matching consumer wire example mismatch"):
        check.main()


def test_discovery_examples_required_and_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(check, "SERVICE", tmp_path)
    target, manifest = relabel(tmp_path, "21.1.1")
    name = "examples/link-discovery.json"
    record = manifest["artifacts"].pop(name)
    save(target, manifest)
    with pytest.raises(ValueError, match="Incomplete workflow release manifest"):
        check.main()
    manifest["artifacts"][name] = record
    examples = json.loads((target / name).read_text())
    examples[0]["value"]["items"][0]["body_raw"] = "must not enter discovery"
    add_artifact(target, manifest, name, json.dumps(examples))
    save(target, manifest)
    with pytest.raises(ValueError, match="Discovery wire example mismatch"):
        check.main()


@pytest.mark.parametrize(
    "version,name",
    [
        ("22.0.1", "review-projection"),
        ("24.0.0", "evaluation"),
    ],
)
def test_current_projection_artifact_is_required(tmp_path, monkeypatch, version, name):
    monkeypatch.setattr(check, "SERVICE", tmp_path)
    target, manifest = relabel(tmp_path, version)
    manifest["artifacts"].pop("examples/" + name + ".json")
    save(target, manifest)
    with pytest.raises(ValueError, match="Incomplete workflow release manifest"):
        check.main()


@pytest.mark.parametrize(
    "name,title",
    [
        ("review-projection", "Review projection"),
        ("evaluation", "Evaluation"),
    ],
)
def test_current_projection_examples_are_schema_checked(
    tmp_path, monkeypatch, name, title
):
    monkeypatch.setattr(check, "SERVICE", tmp_path)
    target, manifest = relabel(tmp_path, "24.0.0")
    filename = "examples/" + name + ".json"
    examples = json.loads((target / filename).read_text())
    example = next(row for row in examples if row.get("schema_valid", True))
    example["value"] = None
    add_artifact(target, manifest, filename, json.dumps(examples))
    save(target, manifest)
    with pytest.raises(ValueError, match=title + " wire example mismatch"):
        check.main()
