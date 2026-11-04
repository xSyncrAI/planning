"""Runtime isolation of v0.2 and byte preservation of everything frozen (design D5, D1)."""

import fnmatch
import hashlib
import json
import re
import tempfile
from pathlib import Path

import pytest

from synthetic.adversarial.tests.support import REPO, as_json
from synthetic.tests.test_isolation import compose_builds

SERVICE_ROOTS = ("backend/src", "agentic-workflow/src", "frontend/src", "database", "localdev", "scripts")
REFERENCE = re.compile(
    r"catalog/v0\.2|v0\.2-development|adversarial-controls|synthetic\.adversarial|synthetic\.datasets"
)
PLAN_ID = re.compile(rb"\b(DC|DF|DB|AS|AT|FC|SL)\d{1,2}\b")
# SHA-256 of frozen inputs at base commit 279136c. A change here also breaks reseal reproducibility.
FROZEN = {
    "docs/product/xSyncrAI-Fixture-Manifest-v0.1.md": (
        "3b51546c7f349c5c28510286ba861a734edfa2434517a3d3c3b5ec4cba8a16f5"
    ),
    "synthetic/heldout/templates.py": "cebfcc4275bca9944f13862dd6c91a2b08cfd258560c32d4bc012db3c404a3fa",
    "synthetic/heldout/plan.py": "208e0b84a54ec52ab2dc9af3eaa1beddb1a6009c98f7873c3e90d34a7858234e",
    "synthetic/heldout/seal.py": "94f149ea2a5bc73b412dfca037eaf18d82d5a481cd37dfa7007e74c21ef6643f",
    "synthetic/heldout/commitments/v0.1-heldout-1.json": (
        "df89ad0e1de56dbe192988d874daa99d615b1fe1aa87071e74bfddc0d541bd5d"
    ),
    "synthetic/golden/v0.1-development.json": "ed655935bd1fc2ebb935ab9c01f55aa027152bb608d868a2735269942b7e4e2f",
    "synthetic/golden/v0.1-development-render.json": "c6b168f942b1d3a31ebb14212b847f556e74676c24b4b004f9fd0c9361b7942b",
}
FROZEN_TREES = {
    "synthetic/catalog/v0.1": "ebd8dd6e61e8896bce321b01063dc971485b8ec966a473a17c7f6e7ed0793b2c",
    "synthetic/render/catalog/v0.1": "96eba03b372fae7c3ca728303bba785064ef20576ac7eb1c9759910b6004300b",
}
# seal.json of the sealing tool under the throwaway seed 0x11 * 32, recorded before any 020 code changed.
THROWAWAY_SEAL = "10e58369f815598a1df71f24976d0003983b658bb7ecdd3caf96e41dc9c3f881"
RECORDED_FINGERPRINT = {"python_minor": "3.13", "reportlab": "4.4.10"}


def tree_digest(root):
    digest = hashlib.sha256()
    for path in sorted(p for p in (REPO / root).rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        digest.update(path.relative_to(REPO).as_posix().encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


def service_reference_problems(roots):
    problems = []
    for root in roots:
        for path in Path(root).rglob("*"):
            if path.is_file() and path.suffix in (".py", ".ts", ".tsx", ".js", ".mjs", ".sh", ".yaml", ".yml"):
                if REFERENCE.search(path.read_text(errors="ignore")):
                    problems.append(path.name)
    return problems


# ----- isolation -----------------------------------------------------------------------------------------
def test_controls_and_labels_stay_in_the_evaluation_tree(files, rendered):
    for tree in (files, rendered):
        for path in tree:
            if path.startswith(("runtime/", "render/")):
                assert "controls" not in path and "label" not in path and "grouping" not in path, path
    assert "evaluation/adversarial-controls.json" in files


def test_runtime_files_hold_no_plan_id_or_control_vocabulary(files, rendered):
    words = [
        b"instruction_injection",
        b"forbidden_effects",
        b"not_established",
        b"outside_effective_period",
        b"shared_invoice_number",
        b"conflicting_claim",
    ]
    for tree in (files, rendered):
        for path, data in tree.items():
            if path.startswith(("runtime/", "render/")) and not path.endswith(".pdf"):
                assert not PLAN_ID.search(data), path
                assert not any(word in data for word in words), path


def test_runtime_file_names_and_keys_are_opaque(rendered):
    plan_map = as_json(rendered, "evaluation/plan-map.json")
    allowed = re.compile(
        r"(suppliers|purchase_orders|receipts|invoices)\.csv|invoice\.pdf|message-\d+\.eml|statement\.txt|csv\.json|pdf\.json|ingestion\.json"
    )
    tokens = {b["token"] for b in plan_map["batches"].values()}
    for path in rendered:
        if not path.startswith("runtime/"):
            continue
        parts = path.split("/")
        assert parts[1] in tokens and allowed.fullmatch(parts[-1]), path
        assert not re.search(r"DC\d|DB\d|adversar|inject|duplicate|ambig", path, re.I), path


def test_no_service_references_v02(tmp_path):
    assert service_reference_problems([REPO / root for root in SERVICE_ROOTS]) == []


def test_planted_service_reference_fails(tmp_path):
    (tmp_path / "planted.py").write_text('PATH = "synthetic/catalog/v0.2/development"\n')
    assert service_reference_problems([tmp_path]) == ["planted.py"]


def test_build_contexts_and_mounts_cannot_reach_v02():
    text, builds = compose_builds()
    candidates = (
        "synthetic/catalog/v0.2/development/seed.json",
        "synthetic/catalog/v0.2/development/controls.json",
        "synthetic/golden/v0.2-development.json",
        "synthetic/adversarial/tests/oracle.py",
        "output/synthetic/v0.2/development/evaluation/labels/DC70.json",
    )
    assert builds
    for build in builds:
        context = (REPO / build["context"]).resolve()
        dockerfile = REPO / (build["dockerfile"] or f"{build['context']}/Dockerfile")
        if context == REPO.resolve():
            ignore = dockerfile.with_name(dockerfile.name + ".dockerignore")
            rules = [r.strip() for r in ignore.read_text().splitlines() if r.strip() and not r.startswith("#")]
            assert rules[0] == "**"
            allowed = [r[1:] for r in rules if r.startswith("!")]
            for candidate in candidates:
                assert not any(fnmatch.fnmatch(candidate, rule) for rule in allowed), candidate
        else:
            assert not (context / "synthetic").exists()
        for line in dockerfile.read_text().splitlines():
            if line.startswith(("COPY", "ADD")):
                assert "synthetic" not in line and "output" not in line, line
    for source in re.findall(r"source: (\S+)", text) + re.findall(r"^\s+- (\S+):/", text, re.M):
        assert "synthetic" not in source and "output" not in source, source


def test_generated_v02_output_is_git_ignored():
    import subprocess

    result = subprocess.run(
        ["git", "check-ignore", "-q", "output/synthetic/v0.2/development/dataset.json"], cwd=REPO, capture_output=True
    )
    assert result.returncode == 0


def test_dataset_metadata_states_the_boundary(files):
    dataset = json.loads(files["dataset.json"])
    assert dataset["contract_version"] == "v0.1"
    assert "no result for a rule or model exists" in dataset["fixture_boundary"]
    assert "development-only" in dataset["fixture_boundary"]


def test_action_steps_stay_unexecuted(files):
    assert as_json(files, "evaluation/action-steps.json")["executed"] is False


# ----- preservation --------------------------------------------------------------------------------------
@pytest.mark.parametrize("path", FROZEN)
def test_frozen_file_is_byte_identical(path):
    assert hashlib.sha256((REPO / path).read_bytes()).hexdigest() == FROZEN[path], path


@pytest.mark.parametrize("root", FROZEN_TREES)
def test_frozen_tree_is_byte_identical(root):
    assert tree_digest(root) == FROZEN_TREES[root], root


def test_commitment_record_names_the_sealed_version_only():
    record = json.loads((REPO / "synthetic/heldout/commitments/v0.1-heldout-1.json").read_text())
    assert record["sealed_version"] == "v0.1-heldout-1"
    assert set(record) == {
        "format",
        "sealed_version",
        "dataset_version",
        "versions",
        "toolchain",
        "plan_counts",
        "algorithm",
        "commitment",
    }


def test_v01_generation_matches_its_golden():
    from synthetic.build import Generator, load_catalogue

    files = Generator(load_catalogue()).generate()
    golden = json.loads((REPO / "synthetic/golden/v0.1-development.json").read_text())["files"]
    assert {p: hashlib.sha256(d).hexdigest() for p, d in files.items()} == golden


def test_sealing_tool_is_unchanged_on_a_throwaway_seed():
    """Fixed throwaway seed in a temporary root; never a real root. Bound to the recorded toolchain."""
    from synthetic.heldout import seal as sealing
    from synthetic.render.build import fingerprint_key, toolchain

    fingerprint = fingerprint_key(toolchain())
    if {k: fingerprint[k] for k in RECORDED_FINGERPRINT} != RECORDED_FINGERPRINT:
        pytest.skip("toolchain differs from the fingerprint of the recorded digest")
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "private"
        sealing.init(root)
        (root / "evaluator/seed").chmod(0o600)
        (root / "evaluator/seed").write_bytes(bytes.fromhex("11" * 32))
        sealing.seal(root, "v0.1-heldout-999", commitments=Path(tmp) / "c")
        digest = hashlib.sha256((root / "evaluator/seal.json").read_bytes()).hexdigest()
    assert digest == THROWAWAY_SEAL
