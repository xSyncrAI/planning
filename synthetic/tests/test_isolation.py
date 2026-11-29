"""Isolation evidence (design D14): leakage, imports, build contexts, mounts, held-out absence.

These tests check build and payload isolation only. Database roles, deployment and
storage enforcement of label isolation remain xSyncrAI-019.
"""

import fnmatch
import json
import re
import subprocess

import pytest

from synthetic.build import load_catalogue
from synthetic.tests.support import REPO, generate

PLAN_ID = re.compile(rb"\b(DC|DF|DB|AS|AT|FC)\d{1,2}\b")
HELD_OUT = re.compile(rb"\b(H\d{2}|HF\d+|HB\d+|HA\d+-\d+|HQ\d+)\b")
LABEL_WORDS = [
    "auto_cleared",
    "awaiting_review",
    "human_resolved",
    "rejected",
    "pending_render",
    "unable_to_evaluate",
    "price_mismatch",
    "receipt_coverage",
    "po_quantity_ceiling",
    "possible_duplicate",
    "line_arithmetic",
    "expected",
    "scenario",
    "family",
    "split",
    "seed",
    "plan_id",
    "initial_outcome",
    "because",
]


@pytest.fixture(scope="module")
def files():
    return generate()


def payloads(files):
    return {p: d for p, d in files.items() if p.startswith(("runtime/", "render/"))}


def test_runtime_and_render_contain_no_plan_or_label_metadata(files):
    catalogue = load_catalogue()
    scenarios = {c["scenario"] for b in catalogue["batches"] for c in b["cases"] if c.get("scenario")}
    seed_hex = catalogue["seed"]["seed_hex"].encode()
    seed_id = json.loads(files["dataset.json"])["seed_id"].encode()
    assert payloads(files)
    for path, data in payloads(files).items():
        assert not PLAN_ID.search(data), (path, PLAN_ID.search(data).group(0))
        assert not HELD_OUT.search(data), path
        assert seed_hex not in data and seed_id not in data, path
        for word in LABEL_WORDS:
            assert not re.search(rb"\b" + word.encode() + rb"\b", data), (path, word)
        for scenario in scenarios:
            assert scenario.encode() not in data, (path, scenario)


def test_evaluation_material_stays_in_evaluation_tree(files):
    allowed_roots = ("runtime/", "render/", "evaluation/")
    for path in files:
        assert path.startswith(allowed_roots) or path in ("dataset.json", "handoff-018.json"), path
    for path in files:
        if path.startswith(("runtime/", "render/")):
            assert "label" not in path and "plan-map" not in path and "registry" not in path


def test_no_held_out_entries():
    catalogue = load_catalogue()
    plans = [c["plan_id"] for b in catalogue["batches"] for c in b["cases"]]
    assert all(re.fullmatch(r"DC\d{2}", p) for p in plans) and len(plans) == 69
    for path in (REPO / "synthetic").rglob("*"):
        if path.is_file() and path.suffix in (".json", ".py") and "tests" not in path.parts:
            assert not HELD_OUT.search(path.read_bytes()), path


# Exact host-side 064 verifier entry points; runtime images must exclude them.
HOST_EVALUATOR_VERIFIERS = {
    "scripts/verify_evaluator_environment.py",
    "scripts/verify_evaluator_initial.py",
    "scripts/verify_evaluator_explanation.py",
}


def synthetic_import_problems():
    pattern = re.compile(r"^\s*(from|import)\s+synthetic\b", re.M)
    problems = []
    for root in ("backend/src", "agentic-workflow/src", "frontend/src", "database", "localdev", "scripts"):
        for path in (REPO / root).rglob("*"):
            relative = path.relative_to(REPO).as_posix()
            if relative in HOST_EVALUATOR_VERIFIERS:
                continue
            if path.is_file() and path.suffix in (".py", ".ts", ".tsx", ".js", ".mjs"):
                if pattern.search(path.read_text(errors="ignore")):
                    problems.append(relative)
    return sorted(problems)


def test_no_service_imports_synthetic():
    assert synthetic_import_problems() == []


def test_evaluator_exception_does_not_allow_runtime_or_similar_script(tmp_path, monkeypatch):
    monkeypatch.setattr(__import__(__name__, fromlist=["REPO"]), "REPO", tmp_path)
    for name in ("backend/src/leak.py", "scripts/verify_evaluator_initial_extra.py"):
        path = tmp_path / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("from synthetic.evaluation import EvaluationError\n")
    assert synthetic_import_problems() == ["backend/src/leak.py", "scripts/verify_evaluator_initial_extra.py"]


def test_host_evaluator_scripts_remain_outside_runtime_build_contexts():
    _, builds = compose_builds()
    for build in builds:
        context = (REPO / build["context"]).resolve()
        if context != REPO.resolve():
            assert all(not (REPO / name).resolve().is_relative_to(context) for name in HOST_EVALUATOR_VERIFIERS)
            continue
        dockerfile = REPO / build["dockerfile"]
        rules = dockerfile.with_name(dockerfile.name + ".dockerignore").read_text().splitlines()
        assert "**" in rules
        allowed = [line[1:].strip() for line in rules if line.startswith("!")]
        assert not any(rule.split("/")[0] in {"scripts", "*", "**"} for rule in allowed)


def test_generated_output_is_git_ignored():
    result = subprocess.run(
        ["git", "check-ignore", "-q", "output/synthetic/v0.1/development/dataset.json"], cwd=REPO, capture_output=True
    )
    assert result.returncode == 0


def compose_builds():
    text = (REPO / "compose.yaml").read_text()
    builds = []
    for match in re.finditer(r"^    build: (\S+)$", text, re.M):
        builds.append({"context": match.group(1), "dockerfile": None})
    for match in re.finditer(r"^    build:\n      context: (\S+)\n      dockerfile: (\S+)", text, re.M):
        builds.append({"context": match.group(1), "dockerfile": match.group(2)})
    return text, builds


def test_build_contexts_exclude_generator_and_output():
    _, builds = compose_builds()
    assert builds, "expected compose build definitions"
    for build in builds:
        context = (REPO / build["context"]).resolve()
        dockerfile = REPO / (build["dockerfile"] or f"{build['context']}/Dockerfile")
        ignore = dockerfile.with_name(dockerfile.name + ".dockerignore")
        rules = [r.strip() for r in ignore.read_text().splitlines() if r.strip() and not r.startswith("#")]
        if context == REPO.resolve():
            assert rules[0] == "**", "root build context must deny everything by default"
            allowed = [r[1:] for r in rules if r.startswith("!")]
            for candidate in (
                "synthetic/build.py",
                "synthetic/catalog/v0.1/development/seed.json",
                "output/synthetic/v0.1/development/evaluation/labels/DC01.json",
            ):
                assert not any(fnmatch.fnmatch(candidate, rule) for rule in allowed), candidate
            assert not any(r.split("/")[0] in ("synthetic", "output", "**", "*") for r in allowed)
        else:
            assert REPO / "synthetic" not in [context, *context.parents] and not (context / "synthetic").exists()
        for line in dockerfile.read_text().splitlines():
            if line.startswith(("COPY", "ADD")):
                assert "synthetic" not in line and "output" not in line, line


def test_compose_mounts_exclude_generator_and_output():
    text, _ = compose_builds()
    sources = re.findall(r"source: (\S+)", text) + re.findall(r"^\s+- (\S+):/", text, re.M)
    assert sources
    for source in sources:
        assert "synthetic" not in source and "output" not in source, source
        assert source not in (".", "./"), source
