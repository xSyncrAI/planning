"""Before-and-after mutation evidence for the xSyncrAI-048 preparation validator.

Evidence tooling only. Everything mutated is a disposable generated copy in a temporary directory; no catalogue,
golden, or contract file is touched. Three parts:

1. The independent reviewer's Appendix A, extracted verbatim from independent-review.md, run against the previous
   validator (expected: two detected, four missed) and the current one (expected: six detected).
2. Focused regressions, each run against both validators. A regression counts only if the previous validator misses
   it and the current validator catches it.
3. Two guards: the baseline and the report must keep their recorded SHA-256 digests.

Run from the repository root (the same Python as the validator):

    synthetic/.venv/bin/python tasks/evidence/xSyncrAI-048/mutation_regressions.py
    synthetic/.venv/bin/python tasks/evidence/xSyncrAI-048/mutation_regressions.py --write-report
"""

from __future__ import annotations

import argparse
import ast
import copy
import csv
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CURRENT = HERE / "validate_preparation.py"
BASELINE = HERE / "baseline/validate_preparation.r2.py"
REVIEW = HERE / "independent-review.md"
REPORT = HERE / "mutation-regression-report.md"
REVIEWED = HERE / "baseline/validate_preparation.r3.py"
REVIEWED_SHA256 = "bc12b25dc53044ce1428c13e11801d91acdb74e2f1a33dfb8490a1db8fca809c"  # recorded in the addendum
PROBES = HERE / "rereview-evidence/probes.py"
PROBES_SHA256 = "c6d4013894df8d0ab3935fc1620662259caa203eb8af0ec9d7deed1d08d93654"
PROBE_RESULTS = HERE / "rereview-evidence/results.json"
BASELINE_SHA256 = "b35233c34364d73e0f22ad7a0afee69d14233d27a76e11e730630f045c6c134f"  # recorded in the review
REVIEW_SHA256 = "3390a55b325056cbffcd716e78284a5a6b65bde725d5864c4f11630d8f34364e"
APPENDIX_RESULTS = (
    ("baseline", False),
    ("filled DC87 PO", True),
    ("shared demand", True),
    ("wrong coverage code", True),
    ("wrong ceiling limit", True),
    ("wrong price operand", True),
    ("missing participant", True),
)
PREVIOUS_APPENDIX = {"filled DC87 PO": True, "shared demand": True}
ENV = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}


def load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def appendix_code() -> str:
    text = REVIEW.read_text(encoding="utf-8")
    return re.search(r"## Appendix A.*?```python\n(.*?)```", text, re.DOTALL).group(1)


def run_appendix(validator: Path, work: Path) -> dict[str, list]:
    """Run Appendix A unchanged. It loads the validator from a fixed path, so a shim tree supplies that path."""
    shim = work / f"shim-{validator.stem}"
    target = shim / "tasks/evidence/xSyncrAI-048"
    target.mkdir(parents=True)
    shutil.copy(validator, target / "validate_preparation.py")
    for name in ("synthetic", "backend", "docs"):
        (shim / name).symlink_to(ROOT / name)
    script = work / f"appendix-{validator.stem}.py"
    script.write_text(appendix_code(), encoding="utf-8")
    result = subprocess.run(
        [sys.executable, str(script)], cwd=shim, env=ENV, text=True, capture_output=True, check=True
    )
    found = {}
    for line in result.stdout.splitlines():
        for name, _ in APPENDIX_RESULTS:
            if line.startswith(f"{name} ["):
                found[name] = ast.literal_eval(line[len(name) + 1 :])
    return found


# ---------------------------------------------------------------- focused regressions


def batch(version: str, name: str) -> tuple[str, str]:
    return version, f"evaluation/batches/{name}.json"


def label(version: str, case: str) -> tuple[str, str]:
    return version, f"evaluation/labels/{case}.json"


def edit(j: dict, *keys, **updates) -> None:
    for key in keys:
        j = j[key]
    j.update(updates)


def remove(j: dict, *keys) -> None:
    for key in keys[:-1]:
        j = j[key]
    del j[keys[-1]]


def participants(j: dict, line: str) -> list:
    return j["po_lines"][line]["participants"]


def ghost(j: dict) -> None:
    person = copy.deepcopy(participants(j, "P76/1")[0])
    person["case"] = "DC81"
    participants(j, "P76/1").append(person)


# Each entry: (gap, description, file, change). Every one must be missed before and caught after.
REGRESSIONS = (
    (
        "code",
        "Coverage code removed on a failing PO line (DB22 P74/1)",
        batch("v02", "DB22"),
        lambda j: edit(j, "po_lines", "P74/1", "receipt_coverage", code=None),
    ),
    (
        "code",
        "Ceiling code replaced on a failing PO line (DB13 P33/1)",
        batch("v01", "DB13"),
        lambda j: edit(j, "po_lines", "P33/1", "po_quantity_ceiling", code="receipt_coverage_shortfall"),
    ),
    (
        "code",
        "Coverage category changed to input (DB23 P76/1)",
        batch("v02", "DB23"),
        lambda j: edit(j, "po_lines", "P76/1", "receipt_coverage", category="input"),
    ),
    (
        "code",
        "Case-level price category changed to input (DC55)",
        label("v01", "DC55"),
        lambda j: edit(j, "checks", "lines", "1", "unit_price_vs_po", category="input"),
    ),
    (
        "code",
        "Business code invented on an unavailable PO line (DB25 P85/1)",
        batch("v02", "DB25"),
        lambda j: edit(j, "po_lines", "P85/1", "receipt_coverage", code="receipt_coverage_shortfall"),
    ),
    (
        "code",
        "Execution state changed on a passing check (DC01 total)",
        label("v01", "DC01"),
        lambda j: edit(j, "checks", "invoice", "invoice_total_arithmetic", execution_state="processing_failed"),
    ),
    (
        "code",
        "Passing check removed from a label (DC01 `currency_supported`)",
        label("v01", "DC01"),
        lambda j: remove(j, "checks", "invoice", "currency_supported"),
    ),
    (
        "code",
        "Issue code changed (DC70 total issue)",
        label("v02", "DC70"),
        lambda j: j["issues"][2].update(code="price_mismatch"),
    ),
    (
        "code",
        "Reference finding code changed (DB14)",
        batch("v01", "DB14"),
        lambda j: j["reference_issues"][0].update(code="reference_relationship_conflict"),
    ),
    (
        "operand",
        "Ceiling demand operand changed (DB13 P33/1)",
        batch("v01", "DB13"),
        lambda j: edit(j, "po_lines", "P33/1", "po_quantity_ceiling", "compared", "confirmed_demand", exact="79"),
    ),
    (
        "operand",
        "Ceiling potential demand operand changed (DB26 P87B/1)",
        batch("v02", "DB26"),
        lambda j: edit(j, "po_lines", "P87B/1", "po_quantity_ceiling", "compared", "potential_demand", exact="0"),
    ),
    (
        "operand",
        "PO price operand changed (DC70 L1)",
        label("v02", "DC70"),
        lambda j: edit(j, "checks", "lines", "1", "unit_price_vs_po", "compared", "po_unit_price", exact="205.0001"),
    ),
    (
        "operand",
        "Stated total operand changed while the result stays `fail` (DC70)",
        label("v02", "DC70"),
        lambda j: edit(j, "checks", "invoice", "invoice_total_arithmetic", "compared", "stated_total", exact="14800"),
    ),
    (
        "operand",
        "Tax operand changed (DC01)",
        label("v01", "DC01"),
        lambda j: edit(j, "checks", "invoice", "invoice_total_arithmetic", "compared", "tax", exact="1"),
    ),
    (
        "operand",
        "Line amount operand in a total changed (DC50)",
        label("v01", "DC50"),
        lambda j: j["checks"]["invoice"]["invoice_total_arithmetic"]["compared"]["line_amounts"][0].update(exact="200"),
    ),
    (
        "operand",
        "Line quantity operand changed (DC46)",
        label("v01", "DC46"),
        lambda j: edit(j, "checks", "lines", "1", "line_arithmetic", "compared", "quantity", exact="4"),
    ),
    (
        "operand",
        "Unit operand changed (DC62)",
        label("v01", "DC62"),
        lambda j: edit(j, "checks", "lines", "1", "unit_compatibility", "compared", "po_unit", exact="BOX"),
    ),
    (
        "operand",
        "Invoice value metric changed (DC70 L1)",
        label("v02", "DC70"),
        lambda j: edit(j, "metrics", "1", "invoice_value", exact="8601"),
    ),
    (
        "operand",
        "PO-line shortfall metric changed (DB23 P76/1)",
        batch("v02", "DB23"),
        lambda j: edit(j, "po_lines", "P76/1", "metrics", "coverage_shortfall_quantity", exact="30"),
    ),
    (
        "operand",
        "Per-case exposure metric invented on a shared shortfall (DC76)",
        label("v02", "DC76"),
        lambda j: j["metrics"].update(
            {
                "1": {
                    "invoice_value": {"display": "7500.00", "exact": "7500"},
                    "unsupported_quantity_value": {"display": "2500.00", "exact": "2500"},
                }
            }
        ),
    ),
    (
        "operand",
        "Duplicate compared total changed (DC79)",
        label("v02", "DC79"),
        lambda j: edit(
            j, "checks", "invoice", "duplicate_detection", "compared", "this_record", "invoice_total", exact="5501"
        ),
    ),
    (
        "operand",
        "Duplicate candidate renamed (DC79)",
        label("v02", "DC79"),
        lambda j: edit(j, "checks", "invoice", "duplicate_detection", candidates=["DC81"]),
    ),
    (
        "participation",
        "Participant removed from an unselected case's line (DB1 P11/1, DC12)",
        batch("v01", "DB1"),
        lambda j: edit(j, "po_lines", "P11/1", participants=participants(j, "P11/1")[:1]),
    ),
    (
        "participation",
        "Participant removed on a line outside the pack (DB20 P63/1, DC63)",
        batch("v01", "DB20"),
        lambda j: edit(j, "po_lines", "P63/1", participants=[]),
    ),
    (
        "participation",
        "Unselected case's demand class changed (DB19 P52/1)",
        batch("v01", "DB19"),
        lambda j: participants(j, "P52/1")[0].update(demand_class="confirmed"),
    ),
    ("participation", "Participant from another batch family added (DB23 P76/1)", batch("v02", "DB23"), ghost),
    (
        "participation",
        "Participant repeated (DB22 P72/1)",
        batch("v02", "DB22"),
        lambda j: participants(j, "P72/1").append(copy.deepcopy(participants(j, "P72/1")[0])),
    ),
    (
        "participation",
        "Participant quantity changed (DB23 P76/1, DC77)",
        batch("v02", "DB23"),
        lambda j: participants(j, "P76/1")[1].update(quantity="20"),
    ),
    (
        "participation",
        "Case-level result upgraded while the PO line fails (DB23 P76/1, DC76)",
        batch("v02", "DB23"),
        lambda j: participants(j, "P76/1")[0]["case_results"]["receipt_coverage"].update(
            result="pass", code=None, category=None
        ),
    ),
    (
        "participation",
        "Potential participant's result upgraded (DB26 P87A/1, DC87)",
        batch("v02", "DB26"),
        lambda j: participants(j, "P87A/1")[1]["case_results"]["receipt_coverage"].update(result="pass"),
    ),
    (
        "participation",
        "Contributing receipt removed (DB22 P72/1)",
        batch("v02", "DB22"),
        lambda j: edit(
            j, "po_lines", "P72/1", contributing_receipts=j["po_lines"]["P72/1"]["contributing_receipts"][:2]
        ),
    ),
    (
        "participation",
        "Result changed on an omitted arithmetic control's PO line (DB19 P46/1)",
        batch("v01", "DB19"),
        lambda j: edit(j, "po_lines", "P46/1", "receipt_coverage", result="fail"),
    ),
    (
        "participation",
        "PO line removed from a batch label (DB22 P75/2)",
        batch("v02", "DB22"),
        lambda j: remove(j, "po_lines", "P75/2"),
    ),
)


def fresh(module, base: Path) -> dict:
    return {key: module.Dataset(key, base / key) for key in ("v01", "v02")}


def failures(module, domains: dict, base: Path) -> list[str]:
    checks = module.Checks()
    try:
        module.compare_selected(fresh(module, base), domains, checks)
    except Exception as error:  # noqa: BLE001 - a crash is not detection evidence; report it separately.
        return [f"CRASH {type(error).__name__}: {error}"]
    return checks.failures


def run_regressions(previous, current, domains: dict, base: Path) -> list[dict]:
    rows = []
    for gap, description, (version, relative), change in REGRESSIONS:
        path = base / version / relative
        original = path.read_bytes()
        value = json.loads(original)
        change(value)
        path.write_text(json.dumps(value), encoding="utf-8")
        try:
            before = failures(previous, domains, base)
            after = failures(current, domains, base)
        finally:
            path.write_bytes(original)
        rows.append({"gap": gap, "description": description, "before": before, "after": after})
    return rows


def raw_regressions(current, domains: dict, base: Path) -> list[dict]:
    """Raw-cell corruption must be seen as a difference from labels, for shared-context cases too."""
    rows = []
    cases = (
        ("Unselected DC12's quantity changed in shared DB1 context", "v01", "DC12", "quantity", "10"),
        ("Unselected DC60's quantity changed in shared DB20 context", "v01", "DC60", "quantity", "99"),
    )
    for description, version, case, column, value in cases:
        dataset = current.Dataset(version, base / version)
        row = dataset.case_rows(case)[0]
        batch_name = dataset.label(case)["identity"]["batch"]
        folder = dataset.root / "runtime" / dataset.plan[batch_name]["token"]
        for path in folder.glob("*/invoices.csv"):
            original = path.read_bytes()
            with path.open(newline="", encoding="utf-8") as handle:
                records = list(csv.DictReader(handle))
            hits = [r for r in records if r["source_invoice_record_id"] == row["source_invoice_record_id"]]
            if not hits:
                continue
            hits[0][column] = value
            with path.open("w", newline="", encoding="utf-8") as handle:
                writer = csv.DictWriter(handle, fieldnames=list(records[0]))
                writer.writeheader()
                writer.writerows(records)
            try:
                rows.append({"description": description, "after": failures(current, domains, base)})
            finally:
                path.write_bytes(original)
    return rows


def inventory_regressions(current, domains: dict, base: Path, rendered: dict) -> list[dict]:
    """The R1 inventory must follow raw inputs and document sources on each path."""

    def observe() -> tuple[int, list[str]]:
        data = {key: current.Dataset(key, base / key) for key in ("v01", "v02")}
        checks = current.Checks()
        _, _, facts = current.r1_inventory(data, rendered, checks)
        current.pending_render_checks(data, rendered, checks)
        return len(facts["observations"]), checks.failures

    clean_count, clean_failures = observe()
    rows = [{"description": f"Clean inventory: {clean_count} observations", "after": clean_failures, "clean": True}]

    dataset = current.Dataset("v01", base / "v01")
    token = dataset.plan["DB16"]["token"]
    path = base / "v01/render" / token / "documents.json"
    original = path.read_bytes()
    value = json.loads(original)
    owners = {k: d["render_for"] for k, d in dataset.plan["DB16"]["documents"].items() if "render_for" in d}
    document = next(d for d in value["documents"] if owners.get(d["render_ref"]) == "DC38")
    document["header"]["po_number"] = "PO-1"
    path.write_text(json.dumps(value), encoding="utf-8")
    try:
        _, found = observe()
    finally:
        path.write_bytes(original)
    rows.append({"description": "DC38 controlled-PDF source given a PO number", "after": found})

    row = dataset.case_rows("DC18")[0]
    folder = dataset.root / "runtime" / dataset.plan[dataset.label("DC18")["identity"]["batch"]]["token"]
    for csv_path in folder.glob("*/invoices.csv"):
        original = csv_path.read_bytes()
        with csv_path.open(newline="", encoding="utf-8") as handle:
            records = list(csv.DictReader(handle))
        hits = [r for r in records if r["source_invoice_record_id"] == row["source_invoice_record_id"]]
        if not hits:
            continue
        hits[0]["po_line_number"] = "1"
        with csv_path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=list(records[0]))
            writer.writeheader()
            writer.writerows(records)
        try:
            _, found = observe()
        finally:
            csv_path.write_bytes(original)
        rows.append({"description": "DC18 raw `po_line_number` filled", "after": found})
    return rows


# ---------------------------------------------------------------- closure of re-review findings F1 and F2


def null_limit(j: dict) -> dict:
    return j["po_lines"]["P35/1"]["receipt_coverage"]["compared"]


def alias(line: str, change, *, bad_first: bool):
    """Add a second entry with the same physical PO-line key. `change` may make it contradict the original."""

    def apply(j: dict) -> None:
        copied = copy.deepcopy(j["po_lines"][line])
        change(copied)
        pair = {"REVIEW_ALIAS": copied}
        j["po_lines"] = {**pair, **j["po_lines"]} if bad_first else {**j["po_lines"], **pair}

    return apply


def hidden_pass(entry: dict) -> None:
    entry["receipt_coverage"].update(result="pass", code=None, category=None)
    entry["participants"] = []


def no_change(entry: dict) -> None:
    return None


def repeated_json_key(j: dict) -> str:
    """Write one key twice in the file itself. The later, correct value wins in a plain JSON parse."""
    bad = copy.deepcopy(j["po_lines"]["P76/1"])
    hidden_pass(bad)
    text = json.dumps(j)
    return text.replace('"P76/1": ', f'"P76/1": {json.dumps(bad)}, "P76/1": ', 1)


# (finding, description, file, change). The current validator must detect each; the reviewed one must miss it.
CLOSURE_REGRESSIONS = (
    (
        "F1",
        "Null limit: potential demand 0 changed to 999 (DC35, the reviewer's probe)",
        batch("v01", "DB14"),
        lambda j: null_limit(j)["potential_demand"].update(exact="999"),
    ),
    (
        "F1",
        "Null limit: potential-demand operand omitted (DC35, the reviewer's probe)",
        batch("v01", "DB14"),
        lambda j: null_limit(j).pop("potential_demand"),
    ),
    (
        "F1",
        "Null limit: the `limit` key itself omitted, rather than null (DC35)",
        batch("v01", "DB14"),
        lambda j: null_limit(j).pop("limit"),
    ),
    (
        "F1",
        "Null limit: an extra operand added (DC35)",
        batch("v01", "DB14"),
        lambda j: null_limit(j).update(estimated_limit={"display": "30", "exact": "30"}),
    ),
    (
        "F1",
        "Null limit on an unselected case's line: potential demand changed (DB20 P63/1, DC63)",
        batch("v01", "DB20"),
        lambda j: j["po_lines"]["P63/1"]["receipt_coverage"]["compared"]["potential_demand"].update(exact="999"),
    ),
    (
        "F2",
        "Alias first: hidden pass and no participants (DB23, the reviewer's probe)",
        batch("v02", "DB23"),
        alias("P76/1", hidden_pass, bad_first=True),
    ),
    ("F2", "Alias first: identical copy (DB23)", batch("v02", "DB23"), alias("P76/1", no_change, bad_first=True)),
    ("F2", "Alias last: identical copy (DB23)", batch("v02", "DB23"), alias("P76/1", no_change, bad_first=False)),
    (
        "F2",
        "Alias first on a null-limit line: hidden numeric limit (DB14 P35/1)",
        batch("v01", "DB14"),
        alias(
            "P35/1",
            lambda e: e["receipt_coverage"]["compared"].update(limit={"display": "35", "exact": "35"}),
            bad_first=True,
        ),
    ),
    ("F2", "Same key written twice in the JSON file: hidden pass (DB23)", batch("v02", "DB23"), repeated_json_key),
)
# Behavior that must hold before and after. These guard against the fix hiding or inventing anything.
CLOSURE_CONTROLS = (
    (
        "Null limit became 0 (DC35)",
        True,
        batch("v01", "DB14"),
        lambda j: null_limit(j).update(limit={"display": "0", "exact": "0"}),
    ),
    (
        "Null limit became a number, 35 (DC35)",
        True,
        batch("v01", "DB14"),
        lambda j: null_limit(j).update(limit={"display": "35", "exact": "35"}),
    ),
    (
        "Unknown limit reported as `pass` (DC35)",
        True,
        batch("v01", "DB14"),
        lambda j: j["po_lines"]["P35/1"]["receipt_coverage"].update(result="pass", code=None),
    ),
    (
        "Unknown limit reported as a numeric failure (DC35)",
        True,
        batch("v01", "DB14"),
        lambda j: j["po_lines"]["P35/1"]["receipt_coverage"].update(
            result="fail", code="receipt_coverage_shortfall", category="business"
        ),
    ),
    (
        "Alias last: hidden pass and no participants (DB23)",
        True,
        batch("v02", "DB23"),
        alias("P76/1", hidden_pass, bad_first=False),
    ),
)


def apply_change(path: Path, change) -> bytes:
    original = path.read_bytes()
    value = json.loads(original)
    outcome = change(value)
    path.write_text(outcome if isinstance(outcome, str) else json.dumps(value), encoding="utf-8")
    return original


def rewrite_po_rows(base: Path, current, change) -> tuple[Path, bytes]:
    dataset = current.Dataset("v02", base / "v02")
    plan = dataset.plan["DB23"]
    occurrence = next(o["occurrence_key"] for o in plan["occurrences"].values() if not o.get("introduced_by"))
    path = dataset.root / "runtime" / plan["token"] / occurrence / "purchase_orders.csv"
    original = path.read_bytes()
    with path.open(newline="", encoding="utf-8") as handle:
        records = list(csv.DictReader(handle))
    records = change(records)
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    return path, original


def run_closure(previous, current, domains: dict, base: Path) -> tuple[list[dict], list[dict]]:
    rows, controls = [], []
    for finding, description, (version, relative), change in CLOSURE_REGRESSIONS:
        path = base / version / relative
        original = apply_change(path, change)
        try:
            rows.append(
                {
                    "finding": finding,
                    "description": description,
                    "before": failures(previous, domains, base),
                    "after": failures(current, domains, base),
                }
            )
        finally:
            path.write_bytes(original)

    path, original = rewrite_po_rows(base, current, lambda r: [{**r[0], "ordered_quantity": "999"}, *r])
    try:
        rows.append(
            {
                "finding": "F2",
                "description": "Raw PO row with the same key and a conflicting ordered quantity, placed first (§7.2, DB23)",
                "before": failures(previous, domains, base),
                "after": failures(current, domains, base),
            }
        )
    finally:
        path.write_bytes(original)

    for description, detected, (version, relative), change in CLOSURE_CONTROLS:
        path = base / version / relative
        original = apply_change(path, change)
        try:
            controls.append(
                {
                    "description": description,
                    "expected": detected,
                    "before": failures(previous, domains, base),
                    "after": failures(current, domains, base),
                }
            )
        finally:
            path.write_bytes(original)

    path, original = rewrite_po_rows(base, current, lambda r: [dict(r[0]), *r])
    try:
        controls.append(
            {
                "description": "Identical raw PO row, which §7.2 counts once (DB23)",
                "expected": False,
                "before": failures(previous, domains, base),
                "after": failures(current, domains, base),
            }
        )
    finally:
        path.write_bytes(original)
    return rows, controls


def run_retained_probes() -> dict:
    """Run the reviewer's probes.py unchanged, as the reviewer documented it, from the repository root."""
    result = subprocess.run(
        [sys.executable, str(PROBES)], cwd=ROOT, env=ENV, text=True, capture_output=True, check=True
    )
    return json.loads(result.stdout)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write-report", action="store_true", help="rewrite mutation-regression-report.md")
    options = parser.parse_args()
    problems = []
    if hashlib.sha256(BASELINE.read_bytes()).hexdigest() != BASELINE_SHA256:
        problems.append("baseline validator differs from the reviewed digest")
    if hashlib.sha256(REVIEW.read_bytes()).hexdigest() != REVIEW_SHA256:
        problems.append("independent-review.md changed")
    if hashlib.sha256(REVIEWED.read_bytes()).hexdigest() != REVIEWED_SHA256:
        problems.append("reviewed validator differs from the addendum's digest")
    if hashlib.sha256(PROBES.read_bytes()).hexdigest() != PROBES_SHA256:
        problems.append("rereview-evidence/probes.py changed")

    with tempfile.TemporaryDirectory(prefix="xs048-regress-") as temporary:
        work = Path(temporary)
        before_appendix = run_appendix(BASELINE, work)
        after_appendix = run_appendix(CURRENT, work)

        base = work / "generated"
        for key, dataset in (("v01", "v0.1"), ("v02", "v0.2")):
            subprocess.run(
                [sys.executable, "-m", "synthetic", "generate", "--dataset", dataset, "--out", str(base / key)],
                cwd=ROOT,
                env=ENV,
                check=True,
                capture_output=True,
            )
        current = load(CURRENT, "xs048_current")
        previous = load(BASELINE, "xs048_previous")
        domains = current.parse_domains()
        problems += [f"baseline run: {f}" for f in failures(previous, domains, base)]
        problems += [f"current run: {f}" for f in failures(current, domains, base)]
        rows = run_regressions(previous, current, domains, base)
        raw_rows = raw_regressions(current, domains, base)
        rendered = {}
        for key, dataset in (("v01", "v0.1"), ("v02", "v0.2")):
            rendered[key] = work / f"rendered-{key}"
            subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "synthetic.render",
                    "generate",
                    "--dataset",
                    dataset,
                    "--source",
                    str(base / key),
                    "--out",
                    str(rendered[key]),
                ],
                cwd=ROOT,
                env=ENV,
                check=True,
                capture_output=True,
            )
        inventory_rows = inventory_regressions(current, domains, base, rendered)
        reviewed = load(REVIEWED, "xs048_reviewed")
        problems += [f"reviewed validator clean run: {f}" for f in failures(reviewed, domains, base)]
        closure_rows, closure_controls = run_closure(reviewed, current, domains, base)

    appendix = ["| Reviewer's mutation, unchanged | Previous validator | Current validator |", "| --- | --- | --- |"]
    for name, should_detect in APPENDIX_RESULTS:
        before, after = before_appendix.get(name), after_appendix.get(name)
        if before is None or after is None:
            problems.append(f"Appendix A printed no result for {name}")
            continue
        expected_before = PREVIOUS_APPENDIX.get(name, False)
        if bool(before) != expected_before:
            problems.append(f"Appendix A {name}: previous validator did not reproduce the report")
        if bool(after) != should_detect:
            problems.append(f"Appendix A {name}: current validator gives {after}")
        if name == "baseline":
            appendix.append(f"| {name} | {len(before)} failures | {len(after)} failures |")
        else:
            appendix.append(f"| {name} | {'Detected' if before else 'Missed'} | {'Detected' if after else 'Missed'} |")

    table = ["| Gap | Regression | Previous validator | Current validator |", "| --- | --- | --- | --- |"]
    for row in rows:
        crashed = any(f.startswith("CRASH") for f in row["after"])
        if row["before"] or not row["after"] or crashed:
            problems.append(
                f"regression not valid: {row['description']}: before {row['before'][:2]}, after {row['after'][:2]}"
            )
        table.append(
            f"| {row['gap']} | {row['description']} | {'Detected' if row['before'] else 'Missed'} | {'Detected' if row['after'] else 'Missed'} |"
        )

    raw_table = ["| Raw-cell corruption outside the selected cases | Current validator |", "| --- | --- |"]
    for row in raw_rows:
        if not row["after"]:
            problems.append(f"raw corruption missed: {row['description']}")
        raw_table.append(f"| {row['description']} | {'Detected' if row['after'] else 'Missed'} |")

    inventory_table = ["| R1 inventory input | Current validator |", "| --- | --- |"]
    for row in inventory_rows:
        if row.get("clean"):
            if row["after"]:
                problems.append(f"clean inventory failed: {row['after'][:2]}")
            inventory_table.append(f"| {row['description']} | No failures |")
        else:
            if not row["after"]:
                problems.append(f"inventory corruption missed: {row['description']}")
            inventory_table.append(f"| {row['description']} | {'Detected' if row['after'] else 'Missed'} |")

    retained = json.loads(PROBE_RESULTS.read_text(encoding="utf-8"))
    rerun = run_retained_probes()
    probe_table = [
        "| Reviewer's probe, unchanged | Failures, reviewed validator (retained `results.json`) | Failures, current validator |",
        "| --- | --- | --- |",
    ]
    for old_probe, new_probe in zip(retained["new_adjacent_probes"], rerun["new_adjacent_probes"]):
        if old_probe["failures"]:
            problems.append(f"retained result is not a miss: {old_probe['probe']}")
        if not new_probe["failures"] or any(f.startswith("CRASH") for f in new_probe["failures"]):
            problems.append(f"probe not detected: {new_probe['probe']}: {new_probe['failures'][:2]}")
        probe_table.append(f"| {new_probe['probe']} | {len(old_probe['failures'])} | {len(new_probe['failures'])} |")
    for name in ("presence", "confirmation"):
        if rerun["independent_R1"][name] != retained["independent_R1"][name]:
            problems.append(f"independent R1 {name} counts changed")
    if rerun["independent_R1"]["label_mismatches"]:
        problems.append("independent R1 reports label mismatches")
    limitation = rerun["R1_passing_code_probe"]
    if limitation:
        problems.append("R1 passing-code probe changed; update the note's stated limitation")

    closure_table = ["| Finding | Regression | Reviewed validator | Current validator |", "| --- | --- | --- | --- |"]
    for row in closure_rows:
        crashed = any(f.startswith("CRASH") for f in row["before"] + row["after"])
        if row["before"] or not row["after"] or crashed:
            problems.append(
                f"closure regression not valid: {row['description']}: before {row['before'][:2]}, after {row['after'][:2]}"
            )
        closure_table.append(
            f"| {row['finding']} | {row['description']} | {'Detected' if row['before'] else 'Missed'} | {'Detected' if row['after'] else 'Missed'} |"
        )
    control_table = ["| Control | Expected | Reviewed validator | Current validator |", "| --- | --- | --- | --- |"]
    for row in closure_controls:
        wanted = "Detected" if row["expected"] else "No failures"
        seen = [("Detected" if row[k] else "No failures") for k in ("before", "after")]
        crashed = any(f.startswith("CRASH") for f in row["before"] + row["after"])
        if crashed or seen != [wanted, wanted]:
            problems.append(f"closure control not valid: {row['description']}: {row['before'][:2]}, {row['after'][:2]}")
        control_table.append(f"| {row['description']} | {wanted} | {seen[0]} | {seen[1]} |")

    note = (HERE / "business-acceptance-preparation.md").read_text(encoding="utf-8")
    for line in [*probe_table, *closure_table, *control_table]:
        if line not in note:
            problems.append(f"note lacks closure row: {line[:90]}")

    counts = {}
    for row in rows:
        counts[row["gap"]] = counts.get(row["gap"], 0) + 1
    lines = [
        "# xSyncrAI-048 mutation regression record",
        "",
        "Generated by [`mutation_regressions.py`](mutation_regressions.py); do not edit by hand. Each mutation is applied alone to a disposable generated copy and then restored. The previous validator is the [reviewed baseline](baseline/validate_preparation.r2.py), SHA-256 `"
        + BASELINE_SHA256
        + "`. This shows what the semantic comparison detects. A fresh golden comparison would reject every byte change; that shows artifact integrity, not the correctness of an answer.",
        "",
        "## Reviewer's Appendix A, run unchanged",
        "",
        "The script extracts the block from [the independent review](independent-review.md) and does not edit it.",
        "",
        *appendix,
        "",
        f"## Focused regressions: {len(rows)} ({counts.get('code', 0)} code, {counts.get('operand', 0)} operand, {counts.get('participation', 0)} participation)",
        "",
        "Each regression is valid only if the previous validator misses it and the current validator detects it without crashing.",
        "",
        *table,
        "",
        "## Raw context outside the selected cases",
        "",
        *raw_table,
        "",
        "## R1 inventory follows raw inputs on each path",
        "",
        "The previous validator had no cross-path inventory, so it has no comparable result here.",
        "",
        *inventory_table,
        "",
        "## Re-review closure: F1 and F2",
        "",
        "The reviewed validator is the [one the addendum reviewed](baseline/validate_preparation.r3.py), SHA-256 `"
        + REVIEWED_SHA256
        + "`. Sections above still compare against the older baseline.",
        "",
        "### The reviewer's probes, run unchanged",
        "",
        "`rereview-evidence/probes.py` runs unmodified. Its independent R1 counts stay 22 and 37, with no label mismatches. Its passing-code probe still reports no failures, which is the limitation stated in the note.",
        "",
        *probe_table,
        "",
        f"### Focused regressions: {len(closure_rows)}",
        "",
        "Each is valid only if the reviewed validator misses it and the current validator detects it without crashing.",
        "",
        *closure_table,
        "",
        "### Controls",
        "",
        "These must behave the same before and after: an unknown limit never becomes zero, a pass, or a numeric failure, and an identical raw row stays allowed.",
        "",
        *control_table,
        "",
    ]
    text = "\n".join(lines)
    if options.write_report:
        REPORT.write_text(text, encoding="utf-8")
    if not REPORT.exists() or REPORT.read_text(encoding="utf-8") != text:
        problems.append("mutation-regression-report.md is stale; rerun with --write-report")

    print(
        f"Appendix A: {len(after_appendix)} rows; regressions: {len(rows)}; raw context: {len(raw_rows)}; R1 inventory: {len(inventory_rows)}; closure: {len(closure_rows)} regressions, {len(closure_controls)} controls; problems: {len(problems)}"
    )
    for problem in problems:
        print(f"PROBLEM {problem[:300]}")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
