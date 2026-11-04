"""Prepared demo inputs from a fresh build, with no evaluator material."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from synthetic.demo import __main__ as cli
from synthetic.demo import prepare

REPOSITORY = Path(__file__).resolve().parents[3]
SOURCES = sorted((REPOSITORY / "synthetic" / "demo").glob("*.py"))


@pytest.fixture(scope="module")
def staged(tmp_path_factory):
    staging = tmp_path_factory.mktemp("demo") / "staging"
    manifest = prepare.stage(staging)
    return staging, manifest


@pytest.fixture
def copy(staged, tmp_path):
    target = tmp_path / "copy"
    shutil.copytree(staged[0], target)
    return target


def _files(root, alias):
    return sorted(p.relative_to(root / alias).as_posix() for p in (root / alias).rglob("*") if p.is_file())


def test_fresh_build_has_the_approved_inventory(staged):
    staging, manifest = staged
    alder, birch = (_files(staging, alias) for alias in ("alder", "birch"))
    assert sorted(Path(n).suffix for n in alder) == [".csv"] * 4 + [".eml"] * 2 + [".json"]
    assert sorted(Path(n).suffix for n in birch) == [".csv"] * 3 + [".json", ".pdf"]
    assert manifest["dataset_version"] == "v0.1" and manifest["submitted"] is False


def test_each_file_matches_its_plan_digest(staged):
    staging, manifest = staged
    for organization in manifest["organizations"].values():
        for entry in organization["files"]:
            data = (staging / entry["path"]).read_bytes()
            assert prepare._sha(data) == entry["sha256"] and len(data) == entry["bytes"]


def test_deferred_occurrence_is_absent(staged):
    staging, _ = staged
    plan = json.loads((staging / "alder" / "plan.json").read_text())
    assert len(plan["occurrences"]) == 1 and plan["occurrences"][0]["deferred"] is False
    assert not list((staging / "alder").rglob("document.pdf"))


def test_repeat_build_is_byte_identical(staged, tmp_path):
    second = tmp_path / "second"
    prepare.stage(second)
    assert prepare._tree(staged[0]) == prepare._tree(second)


def test_prepared_files_pass_the_scan(staged):
    assert prepare.scan_problems(staged[0]) == []


def test_organizations_share_no_identifier(staged):
    staging, _ = staged
    assert prepare._identifiers(staging, "alder") and prepare._identifiers(staging, "birch")
    assert prepare.shared_identifiers(staging) == []


def test_planted_shared_identifier_is_detected(copy):
    birch = next((copy / "birch").rglob("suppliers.csv"))
    alder = next((copy / "alder").rglob("suppliers.csv"))
    birch.write_bytes(alder.read_bytes())
    assert prepare.shared_identifiers(copy)


@pytest.mark.parametrize(
    "planted",
    [b"DC14", b"DB2", b"AS10", b"awaiting_review", b"auto_cleared", b"pending_render", b"expected"],
)
def test_planted_evaluator_material_is_detected_and_named(copy, planted):
    path = next((copy / "alder").rglob("message-1.eml"))
    path.write_bytes(path.read_bytes() + b"\n" + planted + b"\n")
    problems = prepare.scan_problems(copy)
    assert any("message-1.eml" in p and "evaluator material" in p for p in problems)
    assert not any(planted.decode() in p for p in problems)


def test_planted_seed_value_is_detected(copy):
    path = next((copy / "birch").rglob("receipts.csv"))
    path.write_bytes(path.read_bytes() + prepare.forbidden_values()[0].encode())
    assert any("receipts.csv" in p for p in prepare.scan_problems(copy))


def test_planted_seed_id_is_detected(copy):
    path = next((copy / "birch").rglob("receipts.csv"))
    path.write_bytes(path.read_bytes() + prepare.forbidden_values()[1].encode())
    assert any("receipts.csv" in p for p in prepare.scan_problems(copy))


def test_planted_evaluation_file_is_detected(copy):
    (copy / "alder" / "evaluation").mkdir()
    (copy / "alder" / "evaluation" / "labels.json").write_text("{}")
    assert any("evaluation/labels.json: not in the manifest" in p for p in prepare.scan_problems(copy))


def test_changed_and_missing_files_are_detected(copy):
    path = next((copy / "alder").rglob("invoices.csv"))
    path.write_bytes(path.read_bytes() + b"x")
    assert any("differs from the manifest" in p for p in prepare.scan_problems(copy))
    path.unlink()
    assert any("invoices.csv: missing" in p for p in prepare.scan_problems(copy))


def test_rendered_evaluation_tree_is_never_copied(staged):
    staging, _ = staged
    assert not list(staging.rglob("plan-map.json")) and not list(staging.rglob("ledger.json"))
    text = (staging / "manifest.json").read_text()
    assert "DB1" not in text and "DB2" not in text


def test_failed_source_verification_writes_nothing(tmp_path):
    def failing(_):
        raise prepare.PrepareError("fixture verification failed")

    staging = tmp_path / "staging"
    with pytest.raises(prepare.PrepareError, match="fixture verification"):
        prepare.stage(staging, builder=failing)
    assert not staging.exists()


def test_inventory_disagreement_stops(tmp_path, monkeypatch):
    monkeypatch.setitem(prepare.EXPECTED, "alder", {".csv": 9})
    with pytest.raises(prepare.PrepareError, match="disagrees with the approved inventory"):
        prepare.stage(tmp_path / "staging")


def test_failed_generator_command_is_named(monkeypatch):
    class Result:
        returncode = 1
        stdout = ""

    monkeypatch.setattr(subprocess, "run", lambda *a, **k: Result())
    with pytest.raises(prepare.PrepareError, match="fixture generation failed"):
        prepare.build_verified_source(Path("/nonexistent"))


def test_toolchain_drift_is_recorded(staged, tmp_path, monkeypatch):
    def drifted(work):
        rendered, _ = prepare.build_verified_source(work)
        return rendered, False

    manifest = prepare.stage(tmp_path / "staging", builder=drifted)
    assert manifest["pdf_bytes_compared_with_golden"] is False


def test_nonempty_staging_refuses(tmp_path):
    staging = tmp_path / "staging"
    staging.mkdir()
    (staging / "x").write_text("x")
    with pytest.raises(prepare.PrepareError, match="not empty"):
        prepare.stage(staging)


def test_publish_is_explicit_and_repeat_changes_nothing(staged, tmp_path):
    out = tmp_path / "output" / "demo"
    assert prepare.publish(staged[0], out) is True
    assert prepare._tree(out) == prepare._tree(staged[0])
    stamp = (out / "manifest.json").stat().st_mtime_ns
    assert prepare.publish(staged[0], out) is False
    assert (out / "manifest.json").stat().st_mtime_ns == stamp


def test_stage_alone_publishes_nothing(staged, tmp_path):
    assert not (tmp_path / "output").exists()


def test_publish_refuses_unknown_content(staged, tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    (out / "developer-notes.txt").write_text("keep")
    with pytest.raises(prepare.PrepareError, match="unknown content"):
        prepare.publish(staged[0], out)
    assert (out / "developer-notes.txt").read_text() == "keep"


def test_publish_refuses_extra_file_in_its_own_output(staged, tmp_path):
    out = tmp_path / "out"
    prepare.publish(staged[0], out)
    (out / "extra.txt").write_text("keep")
    with pytest.raises(prepare.PrepareError, match="unknown content"):
        prepare.publish(staged[0], out)
    assert (out / "extra.txt").exists()


def test_publish_refuses_a_linked_output(staged, tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    out = tmp_path / "out"
    out.symlink_to(real)
    with pytest.raises(prepare.PrepareError, match="symbolic link"):
        prepare.publish(staged[0], out)


def test_publish_refuses_a_staging_folder_that_fails_the_scan(copy, tmp_path):
    (copy / "stray.json").write_text("{}")
    with pytest.raises(prepare.PrepareError, match="failed the scan"):
        prepare.publish(copy, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_cli_has_no_dataset_split_or_generation_option():
    text = (REPOSITORY / "synthetic" / "demo" / "__main__.py").read_text()
    for option in ("--dataset", "--seed", "--split", "--heldout", "--version"):
        assert option not in text
    with pytest.raises(SystemExit):
        cli.main(["stage", "--staging", "x", "--dataset", "v0.2"])


@pytest.mark.parametrize(
    "word",
    ["heldout", "held_out", "XSYNCRAI_HELDOUT", ".xsyncrai", "runtime-inputs", "sealed", "v0.2", "golden --write"],
)
def test_demo_sources_name_no_held_out_material(word):
    for path in SOURCES:
        assert word not in path.read_text(), (path.name, word)


def test_demo_sources_import_no_held_out_tool_or_service():
    for path in SOURCES:
        text = path.read_text()
        for module in ("synthetic.heldout", "from src", "from backend", "localdev", "database."):
            assert module not in text, (path.name, module)


def test_services_and_images_cannot_reach_prepared_files():
    assert "synthetic" not in "\n".join(
        line
        for line in (REPOSITORY / "backend/Dockerfile").read_text().splitlines()
        if line.startswith(("COPY", "ADD"))
    )
    ignore = (REPOSITORY / "backend/Dockerfile.dockerignore").read_text()
    assert ignore.startswith("**") and "output" not in ignore and "synthetic" not in ignore
    assert "output/demo" not in (REPOSITORY / "compose.yaml").read_text()
    for path in (REPOSITORY / "localdev").glob("*.py"):
        assert "output/demo" not in path.read_text()


def test_output_folder_is_ignored_by_git():
    for path in ("output/demo/manifest.json", ".env.compose-demo/demo-claim.json"):
        result = subprocess.run(["git", "check-ignore", "-q", path], cwd=REPOSITORY)
        assert result.returncode == 0, path
