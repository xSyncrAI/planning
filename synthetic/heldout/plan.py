"""Read the public held-out structure plan from the manifest at run time (manifest §7.2, §7.3, §9).

Held-out plan IDs are never written in this package; they are matched by pattern and mapped to
internal IDs that exist only in private evaluator files.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "docs" / "product" / "xSyncrAI-Fixture-Manifest-v0.1.md"
_H = "H"
CASE_ID = re.compile("^" + _H + r"\d{2}$")
CASE_TOKEN = re.compile(_H + r"(\d{2})(?:–" + _H + r"(\d{2}))?")
STEP_ID = re.compile("^" + _H + r"A\d+-\d+$")
STEP_TOKEN = re.compile(_H + r"A(\d+)-(\d+)")
FAMILY_TOKEN = re.compile(_H + r"F(\d+)")
BATCH_TOKEN = re.compile(_H + r"B(\d+)")
REPLAY_TOKEN = re.compile(_H + r"Q(\d+)")
PATHS = {"CSV, PDF": ["csv", "pdf_real"]}
OUTCOMES = {"`auto_cleared`": "auto_cleared", "`awaiting_review`": "awaiting_review"}


class PlanError(ValueError):
    pass


def _table(text, heading, first_column):
    if heading not in text:
        raise PlanError(f"manifest heading {heading!r} not found")
    lines = text.split(heading, 1)[1].splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith(f"| {first_column} |"))
    columns = [c.strip() for c in lines[start].strip("|").split("|")]
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        rows.append(dict(zip(columns, [c.strip() for c in line.strip().strip("|").split("|")], strict=True)))
    return rows


def scenario_type(text):
    """Scenario type without parenthetical notes, which may name plan IDs."""
    return re.sub(r"\s*\([^)]*\)", "", text).strip()


def read_plan(manifest=MANIFEST):
    text = Path(manifest).read_text()
    cases = []
    for row in _table(text, "## 9. Held-out plan", "Plan ID"):
        if not CASE_ID.fullmatch(row["Plan ID"]):
            raise PlanError("unexpected plan ID format in manifest §9")
        cases.append(
            {
                "plan_id": row["Plan ID"],
                "scenario": scenario_type(row["Scenario type"]),
                "family": row["Family"],
                "batch": row["Batch"],
                "paths": PATHS[row["Paths"]],
                "layout": row["Layout"],
                "initial_outcome": OUTCOMES[row["Expected initial"]],
            }
        )
    steps = [r for r in _table(text, "### 7.2 Held-out plan", "ID") if STEP_ID.fullmatch(r["ID"])]
    step_ids = {r["ID"] for r in steps}
    replays = [
        r
        for r in _table(text, "### 7.3 Sequences and affected-case expectations", "Replay")
        if REPLAY_TOKEN.fullmatch(r["Replay"])
    ]
    affected = [
        r
        for r in _table(text, "### 7.3 Sequences and affected-case expectations", "Step")
        if any(s in step_ids for s in re.split(r",\s*", r["Step"]))
    ]
    counts_rows = _table(text, "### 3.2 Held-out plan", "Category")
    counts = {r["Category"]: r["Count"] for r in counts_rows}
    return {"cases": cases, "steps": steps, "replays": replays, "affected": affected, "counts": counts}


def expand_cases(cell):
    """Case IDs named in a cell, expanding ranges such as `<a>–<b>`."""
    found = []
    for match in CASE_TOKEN.finditer(cell):
        first, last = int(match.group(1)), int(match.group(2) or match.group(1))
        found += [f"{_H}{n:02d}" for n in range(first, last + 1)]
    return found


def map_text(cell, mapping):
    """Replace every plan-ID token in a transcribed cell with its internal ID; expand case ranges."""

    def cases(match):
        ids = expand_cases(match.group(0))
        return ", ".join(mapping[i] for i in ids)

    cell = STEP_TOKEN.sub(lambda m: mapping[m.group(0)], cell)
    cell = CASE_TOKEN.sub(cases, cell)
    cell = FAMILY_TOKEN.sub(lambda m: mapping[m.group(0)], cell)
    cell = BATCH_TOKEN.sub(lambda m: mapping[m.group(0)], cell)
    return REPLAY_TOKEN.sub(lambda m: mapping[m.group(0)], cell)
