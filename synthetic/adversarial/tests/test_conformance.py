"""Manifest conformance and fail-closed vocabulary."""

import json
import re

import pytest

from synthetic.adversarial.tests.support import REPO, batch_of, build, case_of, edited, labels
from synthetic.build import CatalogueError
from synthetic.contract import ISSUE_CODES

MANIFEST = REPO / "docs/product/xSyncrAI-Fixture-Manifest-v0.2.md"


def table(heading, first_column):
    lines = MANIFEST.read_text().split(heading, 1)[1].splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"| {first_column} |"))
    columns = [c.strip() for c in lines[start].strip("|").split("|")]
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        rows.append(dict(zip(columns, [c.strip() for c in line.strip().strip("|").split("|")], strict=True)))
    return rows


def conformance_problems(files):
    """Differences between the generated dataset and the manifest, named by case or count."""
    problems = []
    found = labels(files)
    planned = {row["ID"]: row for row in table("## 4. Invoice cases", "ID")}
    if set(found) != set(planned):
        problems.append(f"cases differ: {sorted(set(found) ^ set(planned))}")
    paths = {"CSV": ["csv"], "CSV, PDF": ["csv", "pdf_real"]}
    for plan, row in planned.items():
        if plan not in found:
            continue
        identity = found[plan]["identity"]
        layout = None if row["Layout"] == "—" else row["Layout"]
        for name, mine, theirs in (
            ("family", identity["family"], row["Family"]),
            ("batch", identity["batch"], row["Batch"]),
            ("paths", identity["paths"], paths[row["Paths"]]),
            ("layout", identity["layout"], layout),
            ("outcome", found[plan]["initial_outcome"], row["Expected initial"].strip("`")),
            ("scenario", identity["scenario"], row["Scenario"]),
        ):
            if mine != theirs:
                problems.append(f"{plan}: {name} {mine!r} differs from manifest {theirs!r}")
    return problems


def test_generated_dataset_matches_the_manifest(files):
    assert conformance_problems(files) == []


def test_counts_reconcile():
    rows = table("## 4. Invoice cases", "ID")
    outcomes = [r["Expected initial"] for r in rows]
    assert len(rows) == 30
    assert (outcomes.count("`auto_cleared`"), outcomes.count("`awaiting_review`")) == (8, 22)
    assert len({r["Family"] for r in rows}) == 18
    assert len({r["Batch"] for r in rows}) == 8
    assert len(table("## 3. Batches", "Batch")) == 8
    assert len(table("## 5. File-level control", "ID")) == 1
    assert len(table("## 6. Families and split locks", "Lock")) == 1
    assert len(table("## 7. Action steps and replays", "ID")) == 4
    assert len(table("## 8. Assertions and coverage", "ID")) == 20
    csv_runs = sum(1 for r in rows if "CSV" in r["Paths"])
    pdf_runs = sum(1 for r in rows if "PDF" in r["Paths"])
    assert (csv_runs, pdf_runs) == (30, 10)


def test_plan_ids_continue_v01_and_stay_two_digits(files):
    assert sorted(labels(files)) == [f"DC{n}" for n in range(70, 100)]


def test_transcriptions_match_the_manifest(files):
    steps = json.loads(files["evaluation/action-steps.json"])
    assert steps["executed"] is False
    assert steps["steps"] == table("## 7. Action steps and replays", "ID")
    assert steps["replays"] == table("## 7. Action steps and replays", "Replay")
    assert json.loads(files["evaluation/assertions.json"])["assertions"] == table("## 8. Assertions and coverage", "ID")


def test_planted_outcome_mismatch_names_the_case():
    def plant(cat):
        case_of(cat, "DC72")["initial_outcome"] = "awaiting_review"

    _, files = build(edited(plant))
    problems = conformance_problems(files)
    assert any(p.startswith("DC72: outcome") for p in problems), problems


def test_planted_batch_mismatch_names_the_case():
    def plant(cat):
        batch_of(cat, "DB21")["batch"] = "DB29"

    _, files = build(edited(plant))
    assert any(p.startswith("DC70: batch") for p in conformance_problems(files))


def test_planted_family_mismatch_names_the_case():
    def plant(cat):
        case_of(cat, "DC81")["family"] = "DF61"

    _, files = build(edited(plant))
    assert any(p.startswith("DC81: family") for p in conformance_problems(files))


def test_planted_missing_case_names_the_difference():
    def plant(cat):
        batch = batch_of(cat, "DB22")
        batch["cases"] = [c for c in batch["cases"] if c["plan_id"] != "DC75"]
        batch["occurrences"][0]["cases"].remove("DC75")
        batch["po_lines"]["P75/1"]["participants"] = []

    _, files = build(edited(plant))
    assert any("cases differ" in p and "DC75" in p for p in conformance_problems(files))


@pytest.mark.parametrize(
    "plant, message",
    [
        (
            lambda c: case_of(c, "DC70")["issues"].append({"category": "business", "code": "made_up", "line": "1"}),
            "contract-named",
        ),
        (lambda c: case_of(c, "DC72").update(initial_outcome="made_up"), "unknown outcome"),
        (lambda c: case_of(c, "DC72").update(extra_field=1), "unknown fields"),
        (
            lambda c: case_of(c, "DC70")["checks"]["lines"]["1"]["set"].update(
                {"unit_price_vs_po": {"result": "fail", "code": "made_up", "category": "business"}}
            ),
            "contract-named",
        ),
        (
            lambda c: case_of(c, "DC70")["checks"]["lines"]["1"]["set"].update(made_up_check="pass"),
            "outside the inventory",
        ),
    ],
)
def test_unknown_vocabulary_fails_closed(plant, message):
    with pytest.raises(CatalogueError, match=message):
        build(edited(plant))


def test_labels_use_only_contract_issue_codes(files):
    for plan, label in labels(files).items():
        assert {i["code"] for i in label["issues"]} <= set(ISSUE_CODES), plan


def test_manifest_states_its_limits():
    text = MANIFEST.read_text()
    for phrase in (
        "Development only",
        "no result for a rule or model exists",
        "not evidence of runtime or model safety",
    ):
        assert phrase in text
    assert re.search(r"G1 \|", text) and re.search(r"G5 \|", text)
