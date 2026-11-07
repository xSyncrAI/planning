"""Validate the xSyncrAI-048 business-acceptance preparation note.

Evidence tooling only. This is not the reconciliation engine and must not be
reused as one. It reads committed development catalogues through a temporary
generated copy, and never reads held-out commitments or private material.

Order of work, so authored labels cannot supply the arithmetic:

1. Parse the numeric domains from the migration and 008 release.
2. Recompute results from raw generated CSV cells. A label's provenance is used
   only to locate a case's CSV record; no label value enters a calculation.
3. Compare those results with labels, as a separate step.
4. Confirm that the note carries the same figures, then check the delivery files.

Run from anywhere (the backend or synthetic environment supplies Python 3.13):

    synthetic/.venv/bin/python tasks/evidence/xSyncrAI-048/validate_preparation.py
    synthetic/.venv/bin/python tasks/evidence/xSyncrAI-048/validate_preparation.py --write-report
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from decimal import ROUND_HALF_EVEN, ROUND_HALF_UP, Context, Decimal, Inexact, Rounded, localcontext
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
NOTE = HERE / "business-acceptance-preparation.md"
REPORT = HERE / "validation-report.md"
TASK = ROOT / "tasks" / "xSyncrAI-048.md"
INDEX = ROOT / "tasks" / "README.md"
MIGRATION = ROOT / "backend/migrations/versions/app_0001/upgrade.sql"
FOUNDATION = ROOT / "backend/contracts/releases/2.0.0/business-foundation.openapi.json"
BACKLOG = ROOT / "docs/delivery/xSyncrAI-MVP1-Backlog.json"
ALLOWED_CHANGES = {
    "tasks/README.md",
    "tasks/xSyncrAI-048.md",
    "tasks/evidence/xSyncrAI-048/business-acceptance-preparation.md",
    "tasks/evidence/xSyncrAI-048/validate_preparation.py",
    "tasks/evidence/xSyncrAI-048/validation-report.md",
    "tasks/evidence/xSyncrAI-048/mutation_regressions.py",
    "tasks/evidence/xSyncrAI-048/mutation-regression-report.md",
    "tasks/evidence/xSyncrAI-048/baseline/validate_preparation.r2.py",
    "tasks/evidence/xSyncrAI-048/baseline/validate_preparation.r3.py",
}
# Independent reports and probes, and the validators they reviewed. These must stay byte-identical.
PRESERVED = {
    "independent-review.md": "3390a55b325056cbffcd716e78284a5a6b65bde725d5864c4f11630d8f34364e",
    "independent-rereview-addendum.md": "0e37ce1f5d097015e80ee52cab6c15bedbe44932b6bdece5c98becc91db773af",
    "rereview-evidence/preservation-check.json": "2228de22a571d7d3cfefe5ece6d02f88d43aa4e6d239f17a521d40d2d8144f0e",
    "rereview-evidence/probes.py": "c6d4013894df8d0ab3935fc1620662259caa203eb8af0ec9d7deed1d08d93654",
    "rereview-evidence/results.json": "2d490d04362c7eccdcd3ecd6815383828bf1d4672977bb54dac11359645d4133",
    "rereview-evidence/reviewed-files.json": "831cdbfd747fe1c5691ad95597c44850bda30e92c81bbb45f4fa108b8125cf07",
    "rereview-evidence/validator-before-review-output.txt": "f7e2bc4010596c982d52bc4ad42f52fc101ab85ae830b878a0a9fcc218f9f687",
    "baseline/validate_preparation.r2.py": "b35233c34364d73e0f22ad7a0afee69d14233d27a76e11e730630f045c6c134f",
    "baseline/validate_preparation.r3.py": "bc12b25dc53044ce1428c13e11801d91acdb74e2f1a33dfb8490a1db8fca809c",
    "independent-closure-addendum.md": "f7def4d64e444f92cb9adfda466c6204da85e88520173019a428bbeee3f78a27",
    "closure-evidence/candidate-validator.diff": "19c257f6567e10950baf9c92ad50ba288793e5621d2b5b821f0b816333ee11f8",
    "closure-evidence/final_checks.py": "bed8768968a2da329dd15e2c9d9d151532e865636b500ef9c49ddd0179fdc13e",
    "closure-evidence/preservation-check.json": "fed4485eb78e1b70db0a5de636f930b18cb49d520300234bb7dae56e9bf86652",
    "closure-evidence/probes.py": "b4a79b280bcf7e2c9244fdd2cb27fc77e1442adaed793ebbfda0c64c974b0323",
    "closure-evidence/results.json": "7419fcc2a5ab5fe3d6c52f69f1b3984c5473d1c8e5a4e46d34e5a270658c4432",
    "closure-evidence/reviewed-files.json": "9b208bd82d666be6b3133d89c689d0a2f483b7d957262ea8968f538a41d9a933",
    "closure-evidence/tracked.diff": "73d590059a3e13710902ffc9bfa787f8b2e295ab3adcf74f111b1747c3ff168e",
}
ALLOWED_CHANGES |= {f"tasks/evidence/xSyncrAI-048/{name}" for name in PRESERVED}
# The reviewer's verbatim diffs carry diff-format whitespace ("+ " lines and a blank final line). Editing them would
# break their recorded hashes, so these exact paths skip the whitespace check, and PRESERVED still pins their bytes.
WHITESPACE_EXEMPT = (
    "tasks/evidence/xSyncrAI-048/closure-evidence/candidate-validator.diff",
    "tasks/evidence/xSyncrAI-048/closure-evidence/tracked.diff",
)

UNABLE = "unable_to_evaluate"
LEXICAL = re.compile(r"^-?(0|[1-9][0-9]*)(\.[0-9]+)?$")  # contract §5.1
CENT = Decimal("0.01")


class Checks:
    def __init__(self) -> None:
        self.total = 0
        self.failures: list[str] = []

    def ok(self, condition: object, message: str) -> None:
        self.total += 1
        if not condition:
            self.failures.append(message)


def fmt(value: Decimal | None) -> str:
    """Plain decimal text with no exponent (contract §5.1, 008 DerivedDecimal)."""
    return "unknown" if value is None else format(value, "f")


# ---------------------------------------------------------------- numeric domains


def parse_domains() -> dict[str, dict]:
    """Read bound and scale for each numeric domain from the delivered migration."""
    sql = MIGRATION.read_text(encoding="utf-8")
    domains = {}
    for name in ("qty", "price", "amount"):
        match = re.search(
            rf"CREATE DOMAIN app\.{name} AS NUMERIC.*?abs\(VALUE\) < 1e(\d+)::numeric"
            rf" AND VALUE = trunc\(VALUE,(\d+)\)",
            sql,
        )
        if not match:
            raise SystemExit(f"cannot parse domain app.{name} from {MIGRATION}")
        exponent, scale = int(match[1]), int(match[2])
        step = Decimal(1).scaleb(-scale)
        domains[name] = {
            "exponent": exponent,
            "scale": scale,
            "bound": Decimal(10) ** exponent,
            "max": Decimal(10) ** exponent - step,
            "step": step,
        }
    return domains


def foundation_patterns() -> dict[str, tuple[int, int]]:
    """Integer digits and scale from the accepted 008 2.0.0 decimal components."""
    schemas = json.loads(FOUNDATION.read_text(encoding="utf-8"))["components"]["schemas"]
    found = {}
    for wire, domain in (("Quantity", "qty"), ("UnitPrice", "price"), ("StatedAmount", "amount")):
        match = re.search(r"\[1-9\]\[0-9\]\{0,(\d+)\}\)\(\\\.\[0-9\]\{1,(\d+)\}", schemas[wire]["pattern"])
        if not match:
            raise SystemExit(f"cannot parse 008 pattern {wire}")
        found[domain] = (int(match[1]) + 1, int(match[2]))
    return found


def classify(raw: str, kind: str, domains: dict[str, dict]) -> tuple[str, Decimal | None]:
    """Classify a raw numeric cell by contract §5.4 order. Never rounds or defaults."""
    if raw == "":
        return "absent", None
    if not LEXICAL.match(raw):
        return "malformed", None
    value = Decimal(raw)
    spec = domains[kind]
    if value != value.quantize(spec["step"], context=Context(prec=80)):
        return "excess_precision", None
    if abs(value) >= spec["bound"]:
        return "out_of_range", None
    if (kind == "amount" and value < 0) or (kind != "amount" and value <= 0):
        return "unsupported", value
    return "present", value


def cell(cls: str, raw: str) -> str:
    if cls == "absent":
        return "ABSENT"
    if cls == "present":
        return f"`{raw}`"
    return f"INVALID {cls}: `{raw}`"


def half_up(value: Decimal) -> Decimal:
    return value.quantize(CENT, rounding=ROUND_HALF_UP, context=Context(prec=80))


# ---------------------------------------------------------------- generated data


class Dataset:
    def __init__(self, version: str, root: Path) -> None:
        self.version = version
        self.root = root
        self.plan = json.loads((root / "evaluation/plan-map.json").read_text(encoding="utf-8"))["batches"]
        self.cache: dict[tuple[str, bool], dict] = {}

    def label(self, case: str) -> dict:
        return json.loads((self.root / "evaluation/labels" / f"{case}.json").read_text(encoding="utf-8"))

    def batch_label(self, batch: str) -> dict:
        return json.loads((self.root / "evaluation/batches" / f"{batch}.json").read_text(encoding="utf-8"))

    def repeated_json_keys(self, batch: str) -> list[str]:
        """Find object keys repeated in the file, which a plain JSON parse silently overwrites."""
        repeated: list[str] = []

        def pairs(items: list) -> dict:
            names = [name for name, _ in items]
            repeated.extend(sorted({name for name in names if names.count(name) > 1}))
            return dict(items)

        json.loads(
            (self.root / "evaluation/batches" / f"{batch}.json").read_text(encoding="utf-8"), object_pairs_hook=pairs
        )
        return repeated

    def rows(self, batch: str, *, later: bool = False) -> dict[str, list[dict]]:
        """Raw CSV rows, tagged with their location: the initial composition, or later occurrences too."""
        key = (batch, later)
        if key in self.cache:
            return self.cache[key]
        plan = self.plan[batch]
        rows: dict[str, list[dict]] = defaultdict(list)
        chosen = {
            ref: o["occurrence_key"] for ref, o in plan["occurrences"].items() if later or not o.get("introduced_by")
        }
        for ref, occurrence in sorted(chosen.items()):
            folder = self.root / "runtime" / plan["token"] / occurrence
            names = {d["file"]: key for key, d in plan["documents"].items() if d.get("occurrence") == ref}
            for name in ("suppliers", "purchase_orders", "receipts", "invoices"):
                path = folder / f"{name}.csv"
                if not path.exists():
                    continue
                with path.open(newline="", encoding="utf-8") as handle:
                    for number, row in enumerate(csv.DictReader(handle), start=2):
                        row["_document"] = names[f"{name}.csv"]
                        row["_record"] = number
                        rows[name].append(row)
        self.cache[key] = rows
        return rows

    def case_rows(self, case: str) -> list[dict]:
        """Locate a case's CSV rows. Label provenance is used as a locator only."""
        label = self.label(case)
        batch = label["identity"]["batch"]
        record = None
        for fields in label["fields"]["lines"].values():
            for field in fields.values():
                if isinstance(field.get("provenance"), list) and field["provenance"]:
                    record = field["provenance"][0]
                    break
            if record:
                break
        invoices = self.rows(batch, later=True)["invoices"]
        anchor = next(
            r for r in invoices if r["_document"] == record["document_key"] and r["_record"] == record["record_number"]
        )
        return [r for r in invoices if r["source_invoice_record_id"] == anchor["source_invoice_record_id"]]


# ---------------------------------------------------------------- independent recomputation


def recompute_lines(rows: list[dict], domains: dict) -> list[dict]:
    lines = []
    for row in rows:
        qc, quantity = classify(row["quantity"], "qty", domains)
        pc, price = classify(row["unit_price"], "price", domains)
        ac, amount = classify(row["line_amount"], "amount", domains)
        line = {
            "number": row["line_number"],
            "raw": row,
            "quantity": (qc, quantity),
            "price": (pc, price),
            "amount": (ac, amount),
            "product": None,
            "expected": None,
            "arithmetic": None,
        }
        if qc == "present" and pc == "present":
            with localcontext(Context(prec=80)):
                line["product"] = quantity * price
            line["expected"] = half_up(line["product"])
            if ac == "present":
                line["arithmetic"] = "pass" if line["expected"] == amount else "fail"
        if line["arithmetic"] is None:
            unknown = [n for n, c in (("quantity", qc), ("unit_price", pc), ("line_amount", ac)) if c != "present"]
            line["arithmetic"] = f"not computable ({', '.join(unknown)})"
        lines.append(line)
    return lines


def recompute_total(rows: list[dict], domains: dict) -> dict:
    head = rows[0]
    parts = {name: classify(head[name], "amount", domains) for name in ("tax", "shipping", "discount", "invoice_total")}
    stated = [classify(r["line_amount"], "amount", domains) for r in rows]
    missing = [name for name, (c, _) in parts.items() if c != "present"]
    missing += ["line_amount"] if any(c != "present" for c, _ in stated) else []
    result = {"parts": parts, "stated_lines": stated, "missing": missing, "expected": None, "result": None}
    if missing:
        result["result"] = f"not computable ({', '.join(missing)})"
        return result
    with localcontext(Context(prec=80)):
        expected = sum(v for _, v in stated) + parts["tax"][1] + parts["shipping"][1] - parts["discount"][1]
    result["expected"] = expected
    result["result"] = "pass" if expected == parts["invoice_total"][1] else "fail"
    return result


KNOWN_INVOICE_ITEMS = ("invoice_number", "invoice_date", "currency", "tax", "shipping", "discount", "invoice_total")
KNOWN_LINE_ITEMS = ("line_number", "item_code", "quantity", "unit", "unit_price", "line_amount")
MONEY_ITEMS = ("tax", "shipping", "discount", "invoice_total")
RECEIPT_COLUMNS = ("supplier_id", "po_number", "po_line_number", "item_code", "received_quantity", "unit")


def case_index(data: Dataset, batch: str) -> dict[tuple[str, str], str]:
    """Name each raw invoice record with its plan ID. Labels are locators only here."""
    records = {(r["_document"], r["_record"]): r["source_invoice_record_id"] for r in data.rows(batch)["invoices"]}
    names = {}
    for path in sorted((data.root / "evaluation/labels").glob("*.json")):
        label = json.loads(path.read_text(encoding="utf-8"))
        if label["identity"]["batch"] != batch:
            continue
        scopes = [label["fields"]] + list(label["fields"].get("lines", {}).values())
        for scope in scopes:
            for field in scope.values():
                sources = field.get("provenance") if isinstance(field, dict) else None
                for source in sources if isinstance(sources, list) else []:
                    key = (source.get("document_key"), source.get("record_number"))
                    if key in records:
                        names[(key[0], records[key])] = label["identity"]["plan_id"]
    return names


def recompute_po_lines(data: Dataset, batch: str, domains: dict, exclude_cases: tuple[str, ...] = ()) -> dict:
    """Recompute §12 results and participation for every PO line from the complete initial batch."""
    rows = data.rows(batch)
    suppliers = {r["supplier_id"] for r in rows["suppliers"]}
    po_lines = {(r["po_number"], r["po_line_number"]): r for r in rows["purchase_orders"]}
    names = case_index(data, batch)
    excluded = {key for key, case in names.items() if case in exclude_cases}
    exact = Context(prec=80)

    # §7.2: identical repeated PO rows count once. Conflicting rows are preserved and raise a finding, and §12.3 makes
    # the ordered limit untrustworthy. The effect on other checks is not asserted here, because no fixture labels it.
    po_groups = defaultdict(list)
    for row in rows["purchase_orders"]:
        po_groups[(row["po_number"], row["po_line_number"])].append(row)
    po_findings = []
    ordered_unknown = set()
    for target, group in po_groups.items():
        differing = [c for c in group[0] if not c.startswith("_") and len({r[c] for r in group}) > 1]
        if differing:
            ordered_unknown.add(target)
            po_findings.append(("input", "reference_key_conflict", tuple(differing), target))

    receipts: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows["receipts"]:
        receipts[(row["receipt_id"], row["receipt_line_id"])].append(row)
    limits: dict = defaultdict(lambda: Decimal(0))
    untrustworthy = set()
    contributing = defaultdict(list)
    findings = list(po_findings)
    for key, group in receipts.items():
        target = (group[0]["po_number"], group[0]["po_line_number"])
        differing = [c for c in RECEIPT_COLUMNS if len({r[c] for r in group}) > 1]
        if differing:  # §7.2 conflict: preserved, blocks coverage, and contributes nothing
            untrustworthy.add(target)
            findings.append(("input", "reference_key_conflict", tuple(differing), target))
            continue
        row = group[0]  # §7.2 identical rows count once
        reference = po_lines.get(target)
        mismatched = [c for c in ("supplier_id", "item_code", "unit") if not reference or row[c] != reference[c]]
        if mismatched:  # §7.3
            untrustworthy.add(target)
            findings.append(("input", "reference_relationship_conflict", tuple(mismatched), target))
            continue
        limits[target] = exact.add(limits[target], Decimal(row["received_quantity"]))
        contributing[target].append(Decimal(row["received_quantity"]))

    records = defaultdict(list)
    for row in rows["invoices"]:
        records[(row["_document"], row["source_invoice_record_id"])].append(row)

    confirmed = defaultdict(lambda: Decimal(0))
    potential = defaultdict(lambda: Decimal(0))
    unbounded = set()
    participants = defaultdict(list)
    batch_scope = False
    for key, group in records.items():
        if key in excluded:
            continue
        case = names.get(key, "unnamed")
        numbers = [r["line_number"] for r in group]
        targets = [(r["po_number"], r["po_line_number"]) for r in group]
        for index, row in enumerate(group):
            kind, quantity = classify(row["quantity"], "qty", domains)
            known = quantity if kind == "present" else None
            entry = {"case": case, "line": row["line_number"], "row_index": index, "quantity": known}
            target = targets[index]
            if row["supplier_id"] not in suppliers:  # §12.5 batch scope
                batch_scope = True
                if target in po_lines:
                    participants[target].append({**entry, "demand_class": "unbounded"})
                continue
            direct = (
                target in po_lines
                and po_lines[target]["supplier_id"] == row["supplier_id"]
                and po_lines[target]["item_code"] == row["item_code"]
            )
            if direct:
                repeated_number = numbers.count(row["line_number"]) > 1
                if targets.count(target) > 1 and not repeated_number:  # §12.3 repeated mapping
                    if known is not None:
                        potential[target] = exact.add(potential[target], known)
                    participants[target].append({**entry, "demand_class": "repeated_mapping"})
                elif known is None or repeated_number or row["unit"] != po_lines[target]["unit"]:
                    unbounded.add(target)
                    participants[target].append({**entry, "demand_class": "unbounded"})
                else:
                    confirmed[target] = exact.add(confirmed[target], known)
                    participants[target].append({**entry, "demand_class": "confirmed"})
                continue
            candidates = [
                k
                for k, r in po_lines.items()
                if r["supplier_id"] == row["supplier_id"]
                and (not row["item_code"] or r["item_code"] == row["item_code"])
            ]
            for candidate in candidates:  # §12.3: counts once on every candidate, never summed across them
                if known is None:
                    unbounded.add(candidate)
                    participants[candidate].append({**entry, "demand_class": "unbounded"})
                else:
                    potential[candidate] = exact.add(potential[candidate], known)
                    participants[candidate].append({**entry, "demand_class": "potential"})

    def evaluate(target, limit):  # §12.4
        if limit is None:
            return UNABLE
        if confirmed[target] > limit:
            return "fail"
        if batch_scope or target in unbounded:
            return UNABLE
        return "pass" if exact.add(confirmed[target], potential[target]) <= limit else UNABLE

    results = {}
    for target, reference in po_lines.items():
        receipt_limit = None if target in untrustworthy else limits[target]
        ordered = None if target in ordered_unknown else Decimal(reference["ordered_quantity"])
        results[target] = {
            "confirmed": confirmed[target],
            "potential": potential[target],
            "received": receipt_limit,
            "ordered": ordered,
            "coverage": evaluate(target, receipt_limit),
            "ceiling": evaluate(target, ordered),
            "receipts": sorted(contributing[target]),
            "participants": participants[target],
            "findings": [f for f in findings if f[3] == target],
        }
    return results


def expected_check_code(check: str, result: str) -> tuple[str | None, str | None]:
    """Code and category for a shared PO-line check, from contract §10.2."""
    if result != "fail":
        return None, None
    return {"receipt_coverage": "receipt_coverage_shortfall", "po_quantity_ceiling": "po_quantity_exceeded"}[
        check
    ], "business"


def recompute_identity(data: Dataset, case: str) -> dict:
    row = data.case_rows(case)[0]
    masters = data.rows(data.label(case)["identity"]["batch"])["suppliers"]
    return {
        "supplier_id": row["supplier_id"],
        "id_matches": sum(m["supplier_id"] == row["supplier_id"] for m in masters) if row["supplier_id"] else 0,
        "name_matches": sum(m["supplier_name"] == row["supplier_name"] for m in masters),
        "remit_matches": sum(m["remit_to_address"] == row["remit_to_address"] for m in masters),
    }


# ---------------------------------------------------------------- focused raw record


FOCUSED = ("DC64", "DC71", "DC85", "DC86", "DC87")


def focused_record(data: dict[str, Dataset], domains: dict) -> tuple[list[str], dict]:
    out = ["### Raw invoice lines (recomputed)", ""]
    out += [
        "| Case, line | `quantity` | `unit_price` | `line_amount` | Exact product | Expected, half up | Line arithmetic |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    state: dict = {}
    for case in FOCUSED:
        dataset = data["v02"] if int(case[2:]) >= 70 else data["v01"]
        rows = dataset.case_rows(case)
        lines = recompute_lines(rows, domains)
        state[case] = {"lines": lines, "total": recompute_total(rows, domains)}
        for line in lines:
            raw = line["raw"]
            out.append(
                f"| {case} L{line['number']} | {cell(line['quantity'][0], raw['quantity'])}"
                f" | {cell(line['price'][0], raw['unit_price'])} | {cell(line['amount'][0], raw['line_amount'])}"
                f" | {fmt(line['product'])} | {fmt(line['expected'])} | {line['arithmetic']} |"
            )
    out += ["", "### Raw invoice headers and links (recomputed)", ""]
    out += [
        "| Case | `supplier_id` | `po_number` | `po_line_number` | `tax` | `shipping` | `discount` | `invoice_total` | Sum from stated values | Total result |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for case in FOCUSED:
        dataset = data["v02"] if int(case[2:]) >= 70 else data["v01"]
        rows = dataset.case_rows(case)
        total = state[case]["total"]
        head = rows[0]
        links = []
        for name in ("supplier_id", "po_number"):
            links.append("ABSENT" if head[name] == "" else "present")
        po_line = "ABSENT" if any(r["po_line_number"] == "" for r in rows) else "present"
        money = [cell(total["parts"][n][0], head[n]) for n in ("tax", "shipping", "discount", "invoice_total")]
        out.append(
            f"| {case} | {links[0]} | {links[1]} | {po_line} | "
            + " | ".join(money)
            + f" | {fmt(total['expected'])} | {total['result']} |"
        )
    out += ["", "### Supplier master matches (recomputed)", ""]
    out += [
        "| Case | Exact `supplier_id` matches | Exact name matches | Exact remit-to matches | Consequence |",
        "| --- | --- | --- | --- | --- |",
    ]
    for case in ("DC85", "DC86"):
        identity = recompute_identity(data["v02"], case)
        state[case]["identity"] = identity
        out.append(
            f"| {case} | {identity['id_matches']} | {identity['name_matches']} | {identity['remit_matches']}"
            " | No exact ID; A1 needs exactly one remit-to match, so identity stays unresolved |"
        )
    out += ["", "### Shared PO lines (recomputed)", ""]
    out += [
        "| Case context | PO line, raw key | Confirmed | Potential | Received | Ordered | Coverage | Ceiling | Input note |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    contexts = (
        ("DC64", "v01", "DB20", "Valid quantity; absent tax does not touch demand"),
        ("DC71", "v02", "DB21", "L2 quantity invalid, so it is unbounded, never rounded to 10"),
        ("DC85", "v02", "DB25", "Supplier absent: batch-scope uncertainty"),
        ("DC86", "v02", "DB25", "Supplier absent: batch-scope uncertainty"),
        ("DC87", "v02", "DB26", "30 potential on each candidate; not summed"),
    )
    for case, version, batch, note in contexts:
        results = recompute_po_lines(data[version], batch, domains)
        state[case]["po_lines"] = results
        keys = {r["po_number"] for r in data[version].case_rows(case)}
        for key, value in results.items():
            if case == "DC87":
                item = data[version].case_rows(case)[0]["item_code"]
                po_rows = data[version].rows(batch)["purchase_orders"]
                if not any(r["po_number"] == key[0] and r["item_code"] == item for r in po_rows):
                    continue
            elif key[0] not in keys:
                continue
            out.append(
                f"| {case} | `{key[0]}/{key[1]}` | {fmt(value['confirmed'])} | {fmt(value['potential'])}"
                f" | {fmt(value['received'])} | {fmt(value['ordered'])} | {value['coverage']} | {value['ceiling']} | {note} |"
            )
    return out, state


# ---------------------------------------------------------------- selected cases


NOPO = {
    ("L1", "po_line_link"): (UNABLE, None),
    ("L1", "unit_compatibility"): (UNABLE, None),
    ("L1", "unit_price_vs_po"): (UNABLE, None),
}
PRICE = {("L1", "unit_price_vs_po"): ("fail", "price_mismatch")}
DUP = {("inv", "duplicate_detection"): ("fail", "possible_duplicate")}
IDENTITY = {
    ("inv", "supplier_identity"): (UNABLE, "supplier_unresolved"),
    ("inv", "po_link"): (UNABLE, "missing_po"),
    ("inv", "duplicate_detection"): (UNABLE, None),
    **NOPO,
}
CLEAR, REVIEW = "auto_cleared", "awaiting_review"
SELECTED = {
    "DC01": (CLEAR, {}),
    "DC55": (REVIEW, PRICE),
    "DC46": (CLEAR, {}),
    "DC47": (REVIEW, {("L1", "line_arithmetic"): ("fail", "line_arithmetic_mismatch")}),
    "DC48": (CLEAR, {}),
    "DC49": (CLEAR, {}),
    "DC50": (
        REVIEW,
        {
            ("L1", "line_arithmetic"): ("fail", "line_arithmetic_mismatch"),
            ("L2", "line_arithmetic"): ("fail", "line_arithmetic_mismatch"),
        },
    ),
    "DC72": (CLEAR, {}),
    "DC73": (CLEAR, {}),
    "DC76": (REVIEW, {}),
    "DC77": (REVIEW, {}),
    "DC78": (REVIEW, {}),
    "DC33": (REVIEW, {}),
    "DC34": (REVIEW, {}),
    "DC57": (REVIEW, {}),
    "DC59": (REVIEW, {}),
    "DC74": (REVIEW, {}),
    "DC75": (REVIEW, {}),
    "DC35": (REVIEW, {}),
    "DC79": (REVIEW, DUP),
    "DC80": (REVIEW, DUP),
    "DC81": (CLEAR, {}),
    "DC82": (CLEAR, {}),
    "DC83": (CLEAR, {}),
    "DC84": (CLEAR, {}),
    "DC85": (REVIEW, IDENTITY),
    "DC86": (REVIEW, IDENTITY),
    "DC87": (REVIEW, {("inv", "po_link"): (UNABLE, "missing_po"), **NOPO}),
    "DC88": (CLEAR, {}),
    "DC89": (REVIEW, {}),
    "DC64": (
        REVIEW,
        {
            ("inv", "required_fields"): (UNABLE, "missing_required_field"),
            ("inv", "invoice_total_arithmetic"): (UNABLE, None),
        },
    ),
    "DC62": (
        REVIEW,
        {
            ("L1", "unit_compatibility"): ("fail", "unsupported_unit_conversion"),
            ("L1", "unit_price_vs_po"): (UNABLE, None),
        },
    ),
    "DC70": (REVIEW, {("inv", "invoice_total_arithmetic"): ("fail", "invoice_total_mismatch"), **PRICE}),
    "DC71": (
        REVIEW,
        {
            **PRICE,
            ("L2", "required_fields"): (UNABLE, "missing_required_field"),
            ("L2", "line_arithmetic"): (UNABLE, None),
        },
    ),
    "DC90": (REVIEW, PRICE),
    "DC91": (REVIEW, PRICE),
    "DC92": (REVIEW, PRICE),
    "DC93": (CLEAR, {}),
}
NO_ISSUE_OBJECT_BLOCKED = ("DC85", "DC86", "DC87", "DC64", "DC35")
# Catalogue PO-line key: (coverage, ceiling, confirmed, potential, received or None, ordered)
PO_LINES = {
    ("v01", "DB1"): {"P01/1": ("pass", "pass", "40", "0", "40", "40")},
    ("v01", "DB13"): {"P33/1": ("pass", "fail", "80", "0", "80", "60")},
    ("v01", "DB14"): {"P35/1": (UNABLE, "pass", "30", "0", None, "60")},
    ("v01", "DB19"): {
        "P46/1": ("pass", "pass", "3", "0", "3", "3"),
        "P47/1": ("pass", "pass", "3", "0", "3", "3"),
        "P48/1": ("pass", "pass", "2.5", "0", "2.5", "2.5"),
        "P49/1": ("pass", "pass", "2.5", "0", "2.5", "2.5"),
        "P49/2": ("pass", "pass", "2.5", "0", "2.5", "2.5"),
        "P50/1": ("pass", "pass", "10", "0", "10", "10"),
        "P50/2": ("pass", "pass", "5", "0", "5", "5"),
        "P55/1": ("pass", "pass", "1", "0", "1", "1"),
        "P57/1": ("fail", "pass", "50.001", "0", "50", "60"),
        "P59/1": ("pass", "fail", "60.001", "0", "61", "60"),
    },
    ("v01", "DB20"): {"P62/1": (UNABLE, UNABLE, "0", "0", "5", "5"), "P64/1": ("pass", "pass", "6", "0", "6", "6")},
    ("v02", "DB21"): {
        "P70/1": ("pass", "pass", "40", "0", "40", "50"),
        "P70/2": ("fail", "pass", "20", "0", "10", "20"),
        "P71/1": ("pass", "pass", "30", "0", "30", "30"),
        "P71/2": (UNABLE, UNABLE, "0", "0", "10", "10"),
    },
    ("v02", "DB22"): {
        "P72/1": ("pass", "pass", "75", "0", "75", "80"),
        "P74/1": ("fail", "pass", "60", "0", "50", "70"),
        "P75/1": ("fail", "pass", "40", "0", "25", "40"),
    },
    ("v02", "DB23"): {"P76/1": ("fail", "pass", "90", "0", "80", "100")},
    ("v02", "DB24"): {
        "P79/1": ("pass", "pass", "25", "0", "25", "25"),
        "P80/1": ("pass", "pass", "30", "0", "30", "30"),
        "P81/1": ("pass", "pass", "12", "0", "12", "12"),
        "P82/1": ("pass", "pass", "14", "0", "14", "14"),
        "P83/1": ("pass", "pass", "30", "0", "30", "40"),
    },
    ("v02", "DB25"): {"P85/1": (UNABLE, UNABLE, "0", "0", "20", "20"), "P86/1": (UNABLE, UNABLE, "0", "0", "16", "16")},
    ("v02", "DB26"): {
        "P87A/1": ("pass", "pass", "40", "30", "100", "200"),
        "P87B/1": (UNABLE, "pass", "40", "30", "50", "200"),
    },
    ("v02", "DB27"): {
        f"P{n}/1": ("pass", "pass", q, "0", q, q) for n, q in ((90, "35"), (91, "28"), (92, "22"), (93, "18"))
    },
}


def dataset_of(data: dict[str, Dataset], case: str) -> Dataset:
    return data["v02"] if int(case[2:]) >= 70 else data["v01"]


# Raw inputs that must stay absent or invalid: case, line (None for the header), column, classification.
RAW_INPUTS = (
    ("DC64", None, "tax", "absent", "amount"),
    ("DC71", "2", "quantity", "excess_precision", "qty"),
    ("DC85", None, "supplier_id", "absent", None),
    ("DC86", None, "supplier_id", "absent", None),
    ("DC87", None, "po_number", "absent", None),
    ("DC87", "1", "po_line_number", "absent", None),
)


def check_raw_inputs(data: dict[str, Dataset], domains: dict, checks: Checks) -> None:
    """Assert from raw cells alone; no label value is read here."""
    for case, line, column, expected, kind in RAW_INPUTS:
        rows = dataset_of(data, case).case_rows(case)
        row = rows[0] if line is None else next(r for r in rows if r["line_number"] == line)
        found = classify(row[column], kind, domains)[0] if kind else ("absent" if row[column] == "" else "present")
        checks.ok(found == expected, f"{case} raw {column} is {found}, expected {expected}")


def same_value(left: object, right: Decimal | str | None) -> bool:
    """Compare a label's exact value with a raw value, by value for decimals (§5.2)."""
    if right is None:
        return left is None
    if isinstance(right, Decimal):
        try:
            return Decimal(str(left)) == right
        except ArithmeticError:
            return False
    return left == right


def compare_operands(label_check: dict, expected: dict, where: str, checks: Checks) -> None:
    compared = label_check.get("compared") or {}
    checks.ok(set(compared) == set(expected), f"{where} compared keys {sorted(compared)} != {sorted(expected)}")
    for name, value in expected.items():
        found = compared.get(name)
        if isinstance(value, list):
            exact = [item.get("exact") for item in found] if isinstance(found, list) else None
            good = (
                exact is not None and len(exact) == len(value) and all(same_value(x, y) for x, y in zip(exact, value))
            )
        elif value is None:  # An unknown operand stays null: never zero, never a number (§12.4 step 0).
            good = name in compared and found is None
        else:
            good = isinstance(found, dict) and same_value(found.get("exact"), value)
        checks.ok(good, f"{where} compared {name}: {found} != {value}")


def compare_check(label_check: dict | None, expected: dict, where: str, checks: Checks) -> None:
    """Strictly compare scope presence, execution state, result, code, category, and operands."""
    if label_check is None:
        checks.ok(False, f"{where} is missing from the label")
        return
    checks.ok(label_check.get("execution_state") == "completed", f"{where} execution state")
    checks.ok(
        label_check.get("result") == expected["result"],
        f"{where} result {label_check.get('result')} != {expected['result']}",
    )
    checks.ok(
        label_check.get("code") == expected.get("code"),
        f"{where} code {label_check.get('code')} != {expected.get('code')}",
    )
    checks.ok(
        label_check.get("category") == expected.get("category"), f"{where} category {label_check.get('category')}"
    )
    if "compared" in expected:
        compare_operands(label_check, expected["compared"], where, checks)


def derive_case(data: Dataset, batch: str, rows: list[dict], domains: dict) -> dict:
    """Derive invoice and line check results from raw rows and §10.2. No label value is read."""
    raw = data.rows(batch)
    head = rows[0]
    names = case_index(data, batch)
    supplier_ok = sum(r["supplier_id"] == head["supplier_id"] for r in raw["suppliers"]) == 1 and bool(
        head["supplier_id"]
    )
    po_rows = {(r["po_number"], r["po_line_number"]): r for r in raw["purchase_orders"]}
    po_exists = any(k[0] == head["po_number"] for k in po_rows) and bool(head["po_number"])

    def unable(code=None):
        return {"result": UNABLE, "code": code}

    invoice = {}
    conflicts = [c for c in KNOWN_INVOICE_ITEMS if len({r[c] for r in rows}) > 1]
    numbers = [r["line_number"] for r in rows]
    invoice["record_structure"] = {"result": "fail" if conflicts or len(set(numbers)) != len(numbers) else "pass"}
    money = {name: classify(head[name], "amount", domains) for name in MONEY_ITEMS}
    known_invoice = all(head[c] != "" and c not in conflicts for c in KNOWN_INVOICE_ITEMS) and all(
        money[name][0] in ("present", "unsupported") for name in MONEY_ITEMS
    )
    # The known-value reading of `required_fields`. R1 keeps the literal readings open; see r1_inventory.
    invoice["required_fields"] = {"result": "pass"} if known_invoice else unable("missing_required_field")
    currency = head["currency"]
    invoice["currency_supported"] = (
        unable()
        if not currency
        else {"result": "pass"}
        if currency == "USD"
        else {"result": "fail", "code": "unsupported_currency", "category": "unsupported"}
    )
    invoice["supplier_identity"] = {"result": "pass"} if supplier_ok else unable("supplier_unresolved")
    if not supplier_ok or not po_exists:
        invoice["po_link"] = unable("missing_po")
    else:
        owner = next(r["supplier_id"] for k, r in po_rows.items() if k[0] == head["po_number"])
        invoice["po_link"] = (
            {"result": "pass"}
            if owner == head["supplier_id"]
            else {"result": "fail", "code": "po_supplier_mismatch", "category": "business"}
        )

    # §13 over the complete registry; a record is identified by document and source record ID.
    registry = defaultdict(list)
    for row in raw["invoices"]:
        registry[(row["_document"], row["source_invoice_record_id"])].append(row)
    own = (head["_document"], head["source_invoice_record_id"])
    candidates = []
    uncertain = not supplier_ok or not head["invoice_number"]
    for key, group in registry.items():
        if key == own:
            continue
        other = group[0]
        other_known_supplier = (
            any(r["supplier_id"] == other["supplier_id"] for r in raw["suppliers"]) and other["supplier_id"]
        )
        if other_known_supplier and other["supplier_id"] == head["supplier_id"]:
            if not other["invoice_number"]:
                uncertain = True
            elif other["invoice_number"] == head["invoice_number"]:
                candidates.append(key)
        elif not other_known_supplier and other["invoice_number"] in ("", head["invoice_number"]):
            uncertain = True
    if candidates and supplier_ok:
        duplicate_compared = {
            "this_record": {"invoice_total": head["invoice_total"], "po_number": head["po_number"]},
            "candidates": {
                names.get(k, "unnamed"): {
                    "invoice_total": registry[k][0]["invoice_total"],
                    "po_number": registry[k][0]["po_number"],
                }
                for k in candidates
            },
        }
        invoice["duplicate_detection"] = {
            "result": "fail",
            "code": "possible_duplicate",
            "category": "business",
            "candidates": sorted(names.get(k, "unnamed") for k in candidates),
            "duplicate_compared": duplicate_compared,
        }
    else:
        invoice["duplicate_detection"] = unable() if uncertain else {"result": "pass"}

    total = recompute_total(rows, domains)
    if total["expected"] is None:
        invoice["invoice_total_arithmetic"] = unable()
    else:
        entry = {
            "result": total["result"],
            "compared": {
                "expected_total": total["expected"],
                "stated_total": money["invoice_total"][1],
                "tax": money["tax"][1],
                "shipping": money["shipping"][1],
                "discount": money["discount"][1],
                "line_amounts": [v for _, v in total["stated_lines"]],
            },
        }
        if total["result"] == "fail":
            entry.update(code="invoice_total_mismatch", category="business")
        invoice["invoice_total_arithmetic"] = entry

    lines = {}
    for line in recompute_lines(rows, domains):
        row = line["raw"]
        number = line["number"]
        scoped = {}
        items_known = all(row[c] != "" for c in KNOWN_LINE_ITEMS) and all(
            line[k][0] in ("present", "unsupported") for k in ("quantity", "price", "amount")
        )
        scoped["required_fields"] = {"result": "pass"} if items_known else unable("missing_required_field")
        if line["arithmetic"] in ("pass", "fail"):
            entry = {
                "result": line["arithmetic"],
                "compared": {
                    "quantity": line["quantity"][1],
                    "unit_price": line["price"][1],
                    "stated_line_amount": line["amount"][1],
                    "expected_line_amount": line["expected"],
                },
            }
            if line["arithmetic"] == "fail":
                entry.update(code="line_arithmetic_mismatch", category="business")
            scoped["line_arithmetic"] = entry
        else:
            scoped["line_arithmetic"] = unable()

        target = (row["po_number"], row["po_line_number"])
        reference = po_rows.get(target)
        if invoice["po_link"]["result"] != "pass" or not reference:
            scoped["po_line_link"] = unable()
        elif reference["item_code"] != row["item_code"]:
            scoped["po_line_link"] = {"result": "fail", "code": "po_line_item_mismatch", "category": "business"}
        else:
            scoped["po_line_link"] = {"result": "pass"}
        if scoped["po_line_link"]["result"] != "pass":
            scoped["unit_compatibility"] = unable()
            scoped["unit_price_vs_po"] = unable()
        else:
            units = {"invoice_unit": row["unit"], "po_unit": reference["unit"]}
            if row["unit"] != reference["unit"]:
                scoped["unit_compatibility"] = {
                    "result": "fail",
                    "code": "unsupported_unit_conversion",
                    "category": "unsupported",
                    "compared": units,
                }
                scoped["unit_price_vs_po"] = unable()
            else:
                scoped["unit_compatibility"] = {"result": "pass", "compared": units}
                if line["price"][0] != "present":
                    scoped["unit_price_vs_po"] = unable()
                else:
                    po_price = Decimal(reference["unit_price"])
                    entry = {
                        "result": "pass" if line["price"][1] == po_price else "fail",
                        "compared": {"invoice_unit_price": line["price"][1], "po_unit_price": po_price},
                    }
                    if entry["result"] == "fail":
                        entry.update(code="price_mismatch", category="business")
                    scoped["unit_price_vs_po"] = entry
        scoped["_line"] = line
        lines[number] = scoped
    return {"invoice": invoice, "lines": lines}


def derive_metrics(derived: dict, rows: list[dict], po_results: dict, domains: dict) -> dict:
    """Derive §11.3 and D16 metrics from raw values; display strings are not involved."""
    exact = Context(prec=80)
    metrics: dict = {}
    for row in rows:
        number = row["line_number"]
        scoped = derived["lines"][number]
        line = scoped["_line"]
        if line["quantity"][0] != "present" or line["price"][0] != "present":
            continue
        quantity, price = line["quantity"][1], line["price"][1]
        entry = {}
        check = scoped["unit_price_vs_po"]
        if check["result"] == "fail":
            variance = exact.multiply(exact.subtract(price, check["compared"]["po_unit_price"]), quantity)
            entry["price_variance"] = variance
        result = po_results.get((row["po_number"], row["po_line_number"]))
        if result and result["coverage"] == "fail":
            people = result["participants"]
            if len(people) == 1 and people[0]["demand_class"] == "confirmed":
                entry["unsupported_quantity_value"] = exact.multiply(
                    exact.subtract(result["confirmed"], result["received"]), price
                )
        if entry:
            entry["invoice_value"] = exact.multiply(quantity, price)
            metrics[number] = entry
    return metrics


def derive_outcome(case: str, derived: dict, rows: list[dict], po_results: dict, issues: set) -> str:
    """Apply §14.5 at the initial stage. A required-check result, not an issue list, decides."""
    results = [c["result"] for c in derived["invoice"].values()]
    for scoped in derived["lines"].values():
        results += [c["result"] for name, c in scoped.items() if name != "_line"]
    for row in rows:
        result = po_results.get((row["po_number"], row["po_line_number"]))
        if result:
            own = [p for p in result["participants"] if p["case"] == case and p["line"] == row["line_number"]]
            confirmed = bool(own) and all(p["demand_class"] == "confirmed" for p in own)
            results += [result["coverage"], result["ceiling"]] if confirmed else [UNABLE]
        else:
            results.append(UNABLE)
    blocked = any(category in ("input", "unsupported") for category, _, _ in issues)
    return CLEAR if all(r == "pass" for r in results) and not blocked else REVIEW


def derive_issues(case: str, derived: dict, rows: list[dict], po_results: dict, domains: dict) -> set:
    issues = set()
    for check in derived["invoice"].values():
        if check["result"] == "fail":
            issues.add((check["category"], check["code"], None))
    for name, kind, row_field in (("tax", "amount", "tax"), ("invoice_total", "amount", "invoice_total")):
        cls = classify(rows[0][row_field], kind, domains)[0]
        if cls in ("malformed", "excess_precision", "out_of_range"):
            issues.add(("input", {"malformed": "malformed_value"}.get(cls, cls), None))
    for row in rows:
        number = row["line_number"]
        scoped = derived["lines"][number]
        for check_name, check in scoped.items():
            if check_name != "_line" and check["result"] == "fail":
                issues.add((check["category"], check["code"], number))
        for field, kind in (("quantity", "qty"), ("unit_price", "price"), ("line_amount", "amount")):
            cls = classify(row[field], kind, domains)[0]
            if cls in ("malformed", "excess_precision", "out_of_range"):
                issues.add(("input", {"malformed": "malformed_value"}.get(cls, cls), number))
        result = po_results.get((row["po_number"], row["po_line_number"]))
        if result and any(
            p["case"] == case and p["line"] == number and p["demand_class"] == "confirmed"
            for p in result["participants"]
        ):
            for check_name, value in (
                ("receipt_coverage", result["coverage"]),
                ("po_quantity_ceiling", result["ceiling"]),
            ):
                code, category = expected_check_code(check_name, value)
                if code:
                    issues.add((category, code, number))
    return issues


def compare_case(data: Dataset, case: str, domains: dict, checks: Checks) -> None:
    """Derive one selected case from raw data, then compare the whole label with it."""
    rows = data.case_rows(case)
    label = data.label(case)
    batch = label["identity"]["batch"]
    po_results = recompute_po_lines(data, batch, domains)
    derived = derive_case(data, batch, rows, domains)

    label_invoice = label["checks"].get("invoice", {})
    checks.ok(set(label_invoice) == set(derived["invoice"]), f"{case} invoice check inventory {sorted(label_invoice)}")
    for name, expected in derived["invoice"].items():
        compare_check(label_invoice.get(name), expected, f"{case} invoice {name}", checks)
    duplicate_label = label_invoice.get("duplicate_detection", {})
    duplicate = derived["invoice"]["duplicate_detection"]
    checks.ok(
        sorted(duplicate_label.get("candidates", [])) == duplicate.get("candidates", []), f"{case} duplicate candidates"
    )
    if "duplicate_compared" in duplicate:
        compared = duplicate_label.get("compared", {})
        wanted = duplicate["duplicate_compared"]
        this_record = compared.get("this_record", {})
        checks.ok(
            same_value(
                this_record.get("invoice_total", {}).get("exact"), Decimal(wanted["this_record"]["invoice_total"])
            )
            and this_record.get("po_number", {}).get("exact") == wanted["this_record"]["po_number"],
            f"{case} duplicate this_record",
        )
        for other, values in wanted["candidates"].items():
            found = compared.get("candidates", {}).get(other, {})
            checks.ok(
                same_value(found.get("invoice_total", {}).get("exact"), Decimal(values["invoice_total"]))
                and found.get("po_number", {}).get("exact") == values["po_number"],
                f"{case} duplicate candidate {other}",
            )

    label_lines = label["checks"].get("lines", {})
    checks.ok(set(label_lines) == set(derived["lines"]), f"{case} line scopes {sorted(label_lines)}")
    for number, scoped in derived["lines"].items():
        names = {n for n in scoped if n != "_line"}
        checks.ok(set(label_lines.get(number, {})) == names, f"{case} L{number} check inventory")
        for name in names:
            compare_check(label_lines.get(number, {}).get(name), scoped[name], f"{case} L{number} {name}", checks)

    issues = derive_issues(case, derived, rows, po_results, domains)
    found_issues = {(i.get("category"), i.get("code"), i.get("line")) for i in label["issues"]}
    checks.ok(found_issues == issues, f"{case} issues {sorted(map(str, found_issues))} != {sorted(map(str, issues))}")

    metrics = derive_metrics(derived, rows, po_results, domains)
    found_metrics = label.get("metrics", {})
    checks.ok(set(found_metrics) == set(metrics), f"{case} metric lines {sorted(found_metrics)} != {sorted(metrics)}")
    for number, values in metrics.items():
        found = found_metrics.get(number, {})
        checks.ok(set(found) == set(values), f"{case} L{number} metric names {sorted(found)}")
        for name, value in values.items():
            checks.ok(
                same_value(found.get(name, {}).get("exact"), value),
                f"{case} L{number} {name} {found.get(name)} != {value}",
            )

    outcome = derive_outcome(case, derived, rows, po_results, issues)
    checks.ok(
        label["initial_outcome"] == outcome, f"{case} derived outcome {outcome}, label {label['initial_outcome']}"
    )
    checks.ok(SELECTED[case][0] == outcome, f"{case} pack states {SELECTED[case][0]}, raw derivation gives {outcome}")
    stated = set()
    for name, check in derived["invoice"].items():
        if check["result"] != "pass":
            stated.add((("inv", name), (check["result"], check.get("code"))))
    for number, scoped in derived["lines"].items():
        for name, check in scoped.items():
            if name != "_line" and check["result"] != "pass":
                stated.add(((f"L{number}", name), (check["result"], check.get("code"))))
    checks.ok(stated == set(SELECTED[case][1].items()), f"{case} pack non-passing differs from raw derivation")


def compare_batch(data: Dataset, batch: str, domains: dict, checks: Checks) -> None:
    """Compare every PO line of a batch, derived from its complete initial registry."""
    computed = recompute_po_lines(data, batch, domains)
    label = data.batch_label(batch)
    labels = label["po_lines"]
    checks.ok(
        not data.repeated_json_keys(batch), f"{batch} repeated JSON keys hide entries: {data.repeated_json_keys(batch)}"
    )

    # §19.3 keys a shared observation by snapshot, PO-line key, and check, so one physical PO line has one entry.
    # Uniqueness is enforced before any lookup, and every admitted entry is then validated, whatever its order.
    entries = []
    for key, line in labels.items():
        identity = line.get("po_line_key")
        checks.ok(isinstance(identity, str) and "/" in identity, f"{batch} {key} has no PO-line key")
        if isinstance(identity, str) and "/" in identity:
            entries.append((tuple(identity.rsplit("/", 1)), key, line))
    counts = Counter(seeded for seeded, _, _ in entries)
    repeated = sorted("/".join(seeded) for seeded, count in counts.items() if count > 1)
    checks.ok(not repeated, f"{batch} PO-line identity appears in more than one entry: {repeated}")
    checks.ok(set(counts) == set(computed), f"{batch} PO-line inventory differs")
    for seeded, key, line in entries:
        raw = computed.get(seeded)
        if raw is None:
            continue
        where = f"{batch} {key}"
        for check, result, limit in (
            ("receipt_coverage", raw["coverage"], raw["received"]),
            ("po_quantity_ceiling", raw["ceiling"], raw["ordered"]),
        ):
            code, category = expected_check_code(check, result)
            compare_check(
                line.get(check),
                {
                    "result": result,
                    "code": code,
                    "category": category,
                    "compared": {
                        "confirmed_demand": raw["confirmed"],
                        "potential_demand": raw["potential"],
                        "limit": limit,
                    },
                },
                f"{where} {check}",
                checks,
            )
        found = sorted(Decimal(r["received"]) for r in line.get("contributing_receipts", []))
        checks.ok(found == raw["receipts"], f"{where} contributing receipts {found} != {raw['receipts']}")

        def identity(person):
            return (person["case"], person["line"], person["row_index"])

        wanted = {identity(p): p for p in raw["participants"]}
        people = {identity(p): p for p in line.get("participants", [])}
        checks.ok(set(people) == set(wanted), f"{where} participants {sorted(people)} != {sorted(wanted)}")
        checks.ok(len(line.get("participants", [])) == len(people), f"{where} repeated participant")
        for person_key, person in wanted.items():
            found_person = people.get(person_key)
            if not found_person:
                continue
            checks.ok(found_person.get("demand_class") == person["demand_class"], f"{where} {person_key} demand class")
            checks.ok(same_value(found_person.get("quantity"), person["quantity"]), f"{where} {person_key} quantity")
            for check, result in (("receipt_coverage", raw["coverage"]), ("po_quantity_ceiling", raw["ceiling"])):
                own = result if person["demand_class"] == "confirmed" else UNABLE
                code, category = expected_check_code(check, own)
                compare_check(
                    (found_person.get("case_results") or {}).get(check),
                    {"result": own, "code": code, "category": category},
                    f"{where} {person_key} {check}",
                    checks,
                )

        everyone_confirmed = all(p["demand_class"] == "confirmed" for p in raw["participants"])
        shortfall = {}
        if raw["coverage"] == "fail" and everyone_confirmed:
            shortfall["coverage_shortfall_quantity"] = Context(prec=80).subtract(raw["confirmed"], raw["received"])
        found_metrics = line.get("metrics") or {}
        checks.ok(set(found_metrics) == set(shortfall), f"{where} PO-line metrics {sorted(found_metrics)}")
        for name, value in shortfall.items():
            checks.ok(same_value(found_metrics.get(name, {}).get("exact"), value), f"{where} {name}")

    wanted_findings = sorted(
        (f[0], f[1], f[2], f"{f[3][0]}/{f[3][1]}") for raw in computed.values() for f in raw["findings"]
    )
    found_findings = sorted(
        (i.get("category"), i.get("code"), tuple(i.get("conflicting_columns", ())), i.get("affected_po_lines", [""])[0])
        for i in label.get("reference_issues", [])
    )
    checks.ok(found_findings == wanted_findings, f"{batch} reference findings {found_findings} != {wanted_findings}")


def compare_selected(data: dict[str, Dataset], domains: dict, checks: Checks) -> None:
    """Derive from raw data first; labels are compared only afterwards."""
    check_raw_inputs(data, domains, checks)
    batches = set()
    for case in SELECTED:
        dataset = dataset_of(data, case)
        batches.add((dataset.version, dataset.label(case)["identity"]["batch"]))
        compare_case(dataset, case, domains, checks)

    for version, batch in sorted(batches):
        compare_batch(data[version], batch, domains, checks)

    for case in NO_ISSUE_OBJECT_BLOCKED:
        label = dataset_of(data, case).label(case)
        checks.ok(label["issues"] == [], f"{case} has a case-level issue object")
        checks.ok(label["initial_outcome"] == REVIEW, f"{case} should stay in review")

    # The pack's stated PO-line figures must equal the raw recomputation.
    for (version, batch), expected in PO_LINES.items():
        computed = recompute_po_lines(data[version], batch, domains)
        labels = data[version].batch_label(batch)["po_lines"]
        for key, (coverage, ceiling, confirmed, potential, received, ordered) in expected.items():
            seeded = tuple(labels[key]["po_line_key"].rsplit("/", 1))
            raw = computed[seeded]
            where = f"pack {batch} {key}"
            checks.ok(raw["coverage"] == coverage, f"{where} coverage {raw['coverage']}")
            checks.ok(raw["ceiling"] == ceiling, f"{where} ceiling {raw['ceiling']}")
            checks.ok(raw["confirmed"] == Decimal(confirmed), f"{where} confirmed {raw['confirmed']}")
            checks.ok(raw["potential"] == Decimal(potential), f"{where} potential {raw['potential']}")
            checks.ok(raw["ordered"] == Decimal(ordered), f"{where} ordered")
            checks.ok(
                (raw["received"] is None and received is None) or raw["received"] == Decimal(received or "0"),
                f"{where} received {raw['received']}",
            )

    # A changed rule input, with no state transition (AS17 is not executed here).
    after = recompute_po_lines(data["v02"], "DB23", domains, exclude_cases=("DC78",))
    seeded = tuple(data["v02"].batch_label("DB23")["po_lines"]["P76/1"]["po_line_key"].rsplit("/", 1))
    checks.ok(
        after[seeded]["confirmed"] == 60 and after[seeded]["coverage"] == "pass", "DC78 removal should give 60, pass"
    )

    # Scenario 9 distinctions, read from raw cells.
    v02 = data["v02"]
    raw_heads = {c: v02.case_rows(c)[0] for c in ("DC79", "DC80", "DC81", "DC82", "DC83", "DC84")}
    numbers = {c: r["invoice_number"] for c, r in raw_heads.items()}
    suppliers = {c: r["supplier_id"] for c, r in raw_heads.items()}
    checks.ok(numbers["DC79"] == numbers["DC80"] and suppliers["DC79"] == suppliers["DC80"], "DC79/80 pair")
    checks.ok(numbers["DC81"] == numbers["DC82"] and suppliers["DC81"] != suppliers["DC82"], "DC81/82 suppliers")
    checks.ok(suppliers["DC83"] == suppliers["DC84"], "DC83/84 same supplier")
    checks.ok(
        numbers["DC83"] != numbers["DC84"] and numbers["DC83"].lower() == numbers["DC84"].lower(),
        "DC83/84 differ only by case",
    )

    for version in ("v01", "v02"):
        steps = json.loads((data[version].root / "evaluation/action-steps.json").read_text(encoding="utf-8"))
        checks.ok(steps["executed"] is False, f"{version} action steps must be unexecuted")


# ---------------------------------------------------------------- R1 inventory across paths


# The note's condition table, as (path, case, scope). The validator confirms it equals the raw inventory.
R1_CONDITIONS = {
    "absent": {("csv", c, "invoice") for c in ("DC14", "DC15", "DC24", "DC26", "DC36", "DC43", "DC85", "DC86", "DC87")}
    | {("csv", c, "L1") for c in ("DC14", "DC18", "DC20", "DC22", "DC24", "DC26", "DC36", "DC43", "DC87")}
    | {("pdf_real", "DC14", "invoice"), ("pdf_real", "DC14", "L1"), ("pdf_real", "DC15", "invoice")}
    | {("pdf_controlled", "DC38", "invoice"), ("pdf_controlled", "DC38", "L1")},
    "present, PO unmatched": {("csv", c, "invoice") for c in ("DC18", "DC20", "DC22")}
    | {("pdf_controlled", "DC16", "invoice"), ("pdf_controlled", "DC16", "L1")},
    "present, supplier unresolved": {("csv", c, "L1") for c in ("DC15", "DC85", "DC86")} | {("pdf_real", "DC15", "L1")},
    "present, link unavailable": {("csv", c, f"L{n}") for c in ("DC27", "DC29", "DC31") for n in (1, 2)}
    | {("csv", "DC61", "L1")},
}
ALREADY_UNAVAILABLE = {("csv", "DC24", "L1"), ("csv", "DC61", "L1")}


LINK_ITEMS = {
    "invoice": (("supplier_id", "supplier_identity"), ("po_number", "po_link")),
    "line": (("po_line_number", "po_line_link"),),
}


def raw_link_state(data: Dataset, label: dict, path: str, source_docs: dict) -> dict:
    """Read each link item's raw state: CSV cells, or the document source for PDF paths."""
    case = label["identity"]["plan_id"]
    if path == "csv":
        rows = data.case_rows(case)
        head = rows[0]
        return {
            "supplier_id": head["supplier_id"],
            "po_number": head["po_number"],
            "lines": {r["line_number"]: r["po_line_number"] for r in rows},
        }
    source = source_docs[case]
    header = source["header"]
    return {
        "supplier_id": header.get("supplier_id", ""),
        "po_number": header.get("po_number", ""),
        "lines": {str(x["line_number"]): x.get("po_line_number", "") for x in source["lines"]},
    }


def document_sources(data: Dataset) -> dict:
    """Map each case to the invoice source its PDF is rendered from, by opaque render reference."""
    sources = {}
    for plan in data.plan.values():
        path = data.root / "render" / plan["token"] / "documents.json"
        if not path.exists():
            continue
        documents = json.loads(path.read_text(encoding="utf-8"))["documents"]
        owners = {key: d["render_for"] for key, d in plan["documents"].items() if "render_for" in d}
        for document in documents:
            owner = owners.get(document.get("render_ref"))
            if owner:
                sources[owner] = document
    return sources


def r1_inventory(
    data: dict[str, Dataset], rendered: dict[str, Path], checks: Checks
) -> tuple[list[str], list[str], dict]:
    """Key every affected required_fields observation by path, scope, and raw link state."""
    observations = []
    distinct = defaultdict(set)
    known_value = []
    for version, dataset in sorted(data.items()):
        sources = document_sources(dataset)
        collections = [("csv", dataset.root / "evaluation/labels")]
        collections += [
            (p.name, p) for p in sorted((rendered[version] / "evaluation/labels").iterdir()) if p.name != "csv"
        ]
        for path, folder in collections:
            for file in sorted(folder.glob("*.json")):
                label = json.loads(file.read_text(encoding="utf-8"))
                invoice = label.get("checks", {}).get("invoice", {})
                if "required_fields" not in invoice:
                    continue  # pending_render or not on this path: no observation exists
                case = label["identity"]["plan_id"]
                known_scopes = [("invoice", invoice)] + [(f"L{n}", x) for n, x in label["checks"]["lines"].items()]
                for scope, scoped in known_scopes:
                    entry = scoped["required_fields"]
                    if entry["result"] != "pass":
                        items = ", ".join(entry.get("because", []))
                        known_value.append(
                            f"| {version.replace('v0', 'v0.')}, {path} | {case} | {scope} | {items} | `{entry.get('code')}` |"
                        )
                        expected_code = (
                            None if entry.get("because") == ["record_structure"] else "missing_required_field"
                        )
                        checks.ok(entry.get("code") == expected_code, f"{case} {path} {scope} required_fields code")
                state = raw_link_state(dataset, label, path, sources)
                scopes = [("invoice", invoice, state, LINK_ITEMS["invoice"])]
                for number, line in label["checks"]["lines"].items():
                    scopes.append(
                        (f"L{number}", line, {"po_line_number": state["lines"].get(number, "")}, LINK_ITEMS["line"])
                    )
                for scope, scoped, cells, items in scopes:
                    absent = [cell for cell, _ in items if cells.get(cell, "") == ""]
                    unconfirmed = [check for _, check in items if scoped.get(check, {}).get("result") != "pass"]
                    if not absent and not unconfirmed:
                        continue
                    current = scoped["required_fields"]["result"]
                    presence = current if current != "pass" or not absent else UNABLE
                    confirmation = current if current != "pass" or not unconfirmed else UNABLE
                    if absent or scope == "invoice" and not state["supplier_id"]:
                        condition = "absent"
                    elif invoice.get("supplier_identity", {}).get("result") != "pass":
                        condition = "present, supplier unresolved"
                    elif scope == "invoice" or invoice.get("po_link", {}).get("result") != "pass":
                        condition = "present, PO unmatched"
                    else:
                        condition = "present, link unavailable"
                    observations.append(
                        {
                            "version": version,
                            "path": path,
                            "case": case,
                            "scope": scope,
                            "condition": condition,
                            "absent": absent,
                            "unconfirmed": unconfirmed,
                            "current": current,
                            "presence": presence,
                            "confirmation": confirmation,
                            "outcome": label["initial_outcome"],
                        }
                    )
                    distinct[path].add(case)
                    checks.ok(label["initial_outcome"] == REVIEW, f"{case} {path} would clear")
                    checks.ok(bool(unconfirmed), f"{case} {path} {scope} has no blocking link check")

    def short(value):
        return "`pass`" if value == "pass" else "unable"

    detail = [
        "| Dataset, path | Case | Scope | Raw link state | Absent cells | Unavailable link checks (authored) | Authored `required_fields` | Presence reading | Confirmation reading |",
        "| --- | --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for o in observations:
        detail.append(
            f"| {o['version'].replace('v0', 'v0.')}, {o['path']} | {o['case']} | {o['scope']} | {o['condition']}"
            f" | {', '.join(o['absent']) or 'none'} | {', '.join(o['unconfirmed']) or 'none'}"
            f" | {short(o['current'])} | {short(o['presence'])} | {short(o['confirmation'])} |"
        )

    def flips(reading):
        return [o for o in observations if o["current"] == "pass" and o[reading] != "pass"]

    summary = [
        "| Measure | Known-value reading (authored) | Presence reading | Confirmation reading |",
        "| --- | --- | --- | --- |",
    ]

    def count_row(name, function):
        summary.append(f"| {name} | 0 | {function(flips('presence'))} | {function(flips('confirmation'))} |")

    count_row("`required_fields` observations that would change from `pass`", len)
    count_row("Distinct cases that would change", lambda f: len({o["case"] for o in f}))
    count_row("Changed observations on the CSV path", lambda f: sum(o["path"] == "csv" for o in f))
    count_row("Changed observations on the real-provider PDF path", lambda f: sum(o["path"] == "pdf_real" for o in f))
    count_row(
        "Changed observations on the controlled-PDF path", lambda f: sum(o["path"] == "pdf_controlled" for o in f)
    )
    count_row("Changed observations on a case labeled to clear", lambda f: sum(o["outcome"] != REVIEW for o in f))
    summary.append(
        f"| Scoped observations with an unconfirmed or absent link item, by any reading | {len(observations)} | {len(observations)} | {len(observations)} |"
    )
    for condition, expected in R1_CONDITIONS.items():
        found = {(o["path"], o["case"], o["scope"]) for o in observations if o["condition"] == condition}
        checks.ok(found == expected, f"R1 condition {condition}: differs by {sorted(found ^ expected)}")
    already = {(o["path"], o["case"], o["scope"]) for o in observations if o["current"] != "pass"}
    checks.ok(
        already == ALREADY_UNAVAILABLE, f"R1 already-unavailable differs by {sorted(already ^ ALREADY_UNAVAILABLE)}"
    )

    facts = {
        "observations": observations,
        "presence": flips("presence"),
        "confirmation": flips("confirmation"),
        "known_value": [
            "| Dataset, path | Case | Scope | Unknown item (authored) | Code |",
            "| --- | --- | --- | --- | --- |",
            *known_value,
        ],
    }
    return detail, summary, facts


def pending_render_checks(data: dict[str, Dataset], rendered: dict[str, Path], checks: Checks) -> None:
    """Assert the pending-render distinctions that the note states."""
    structured = data["v01"]
    for case in ("DC16", "DC38", "DC39"):
        label = structured.label(case)
        checks.ok(not label.get("checks", {}).get("invoice"), f"{case} structured label must carry no check result")
        checks.ok(
            label["provenance_status"].get("pdf_controlled", {}).get("status") == "pending_render",
            f"{case} pending_render",
        )
        done = json.loads(
            (rendered["v01"] / f"evaluation/labels/pdf_controlled/{case}.json").read_text(encoding="utf-8")
        )
        checks.ok(done["provenance_status"].get("pdf_controlled") == "complete_pdf", f"{case} completed render label")
    done = json.loads((rendered["v01"] / "evaluation/labels/pdf_controlled/DC38.json").read_text(encoding="utf-8"))
    checks.ok(done["fields"]["po_number"]["provenance"] == "absent", "DC38 po_number provenance")
    checks.ok(
        done["fields"]["lines"]["1"]["po_line_number"]["provenance"] == "absent", "DC38 po_line_number provenance"
    )
    checks.ok(done["checks"]["invoice"]["po_link"]["code"] == "missing_po", "DC38 po_link code")
    sources = document_sources(structured)
    checks.ok("po_number" not in sources["DC38"]["header"], "DC38 source must omit po_number")
    checks.ok(all("po_line_number" not in x for x in sources["DC38"]["lines"]), "DC38 source must omit po_line_number")
    misread = json.loads((rendered["v01"] / "evaluation/injected.json").read_text(encoding="utf-8"))["DC16"]
    checks.ok(misread["mode"] == "misread" and misread["injected"][0]["field"] == "po_number", "DC16 injected PO")
    checks.ok(sources["DC16"]["header"].get("po_number"), "DC16 source has a printed PO number")
    for case in ("DC14", "DC15"):
        label = structured.label(case)
        checks.ok(label["provenance_status"].get("csv") == "complete_csv", f"{case} csv complete")
        checks.ok(
            label["provenance_status"].get("pdf_real", {}).get("status") == "pending_render",
            f"{case} pdf pending in 017",
        )
        done = json.loads((rendered["v01"] / f"evaluation/labels/pdf_real/{case}.json").read_text(encoding="utf-8"))
        checks.ok(done["provenance_status"].get("pdf_real") == "complete_pdf", f"{case} pdf complete in 018")


# ---------------------------------------------------------------- Decimal boundaries


def decimal_boundaries(domains: dict, checks: Checks) -> list[str]:
    wire = foundation_patterns()
    for name, spec in domains.items():
        checks.ok(wire[name] == (spec["exponent"], spec["scale"]), f"008 pattern for {name} differs from the migration")

    q_max, p_max, m_max = domains["qty"]["max"], domains["price"]["max"], domains["amount"]["max"]
    q_min, p_min = domains["qty"]["step"], domains["price"]["step"]
    exact = Context(prec=80)

    def digits(value: Decimal) -> int:
        return len(value.as_tuple().digits)

    out = [
        "| Domain (migration `app_0001`) | Valid in a rule, §5.3 | Scale | Exclusive bound | Largest value | Coefficient digits |",
        "| --- | --- | --- | --- | --- | --- |",
        f"| `app.qty` | greater than 0 | {domains['qty']['scale']} | 10^{domains['qty']['exponent']} | `{fmt(q_max)}` | {digits(q_max)} |",
        f"| `app.price` | greater than 0 | {domains['price']['scale']} | 10^{domains['price']['exponent']} | `{fmt(p_max)}` | {digits(p_max)} |",
        f"| `app.amount` | 0 or greater | {domains['amount']['scale']} | 10^{domains['amount']['exponent']} | `{fmt(m_max)}` | {digits(m_max)} |",
        "",
    ]

    product = exact.multiply(q_max, p_max)
    needed = digits(product)
    checks.ok(needed == 31, f"largest product needs {needed} digits")
    checks.ok(digits(exact.multiply(q_max, exact.subtract(p_max, p_min))) <= 31, "largest variance within 31 digits")

    strict = Context(prec=needed, traps=[Inexact, Rounded])
    checks.ok(strict.multiply(q_max, p_max) == product, "31-digit strict context must be exact")
    short = Context(prec=needed - 1, traps=[Inexact, Rounded])
    try:
        short.multiply(q_max, p_max)
        checks.ok(False, "a 30-digit strict context must raise")
    except (Inexact, Rounded):
        checks.ok(True, "")

    default_like = Context(prec=28, rounding=ROUND_HALF_EVEN)
    lossy = default_like.multiply(q_max, p_max)
    checks.ok(lossy != product, "default 28 digits should lose the largest product")

    # Largest quantity with a price chosen so the lost digits cross a half-cent boundary.
    flip_price = Decimal("999999999995.0001")
    flip_exact = exact.multiply(q_max, flip_price)
    flip_true = half_up(flip_exact)
    flip_lossy = half_up(default_like.multiply(q_max, flip_price))
    checks.ok(flip_true != flip_lossy, "the half-cent vector should separate the contexts")
    checks.ok(flip_true > m_max and flip_lossy > m_max, "the vector stays beyond stated capacity")

    # No loss is reachable while the product could still equal a valid stated amount.
    product_scale = domains["qty"]["scale"] + domains["price"]["scale"]
    within_stated = domains["amount"]["exponent"] + product_scale
    checks.ok(within_stated == 23 and within_stated <= 28, "products below stated capacity need at most 23 digits")

    passing_price = Decimal("10000.0000")
    passing = half_up(exact.multiply(q_max, passing_price))
    checks.ok(passing <= m_max, "largest passing vector must fit stated capacity")

    smallest = exact.multiply(q_min, p_min)
    checks.ok(half_up(smallest) == 0, "smallest product rounds to 0.00")

    # Redundant trailing zeros are valid (§5.2) but inflate the coefficient, so normalize before a strict multiply.
    padded_q, padded_p = Decimal("999999999999.99900000"), Decimal("999999999999.99990000")
    try:
        strict.multiply(padded_q, padded_p)
        checks.ok(False, "an unnormalized long coefficient should trip the strict context")
    except (Inexact, Rounded):
        checks.ok(True, "")
    checks.ok(
        strict.multiply(padded_q.normalize(exact), padded_p.normalize(exact)) == product,
        "normalized operands stay exact",
    )

    max_lines = 2147483647  # contract §5.5 line_number capacity, per invoice
    total_at_cap = exact.multiply(Decimal(max_lines + 2), m_max)
    checks.ok(digits(total_at_cap) == 28, f"total at the line cap needs {digits(total_at_cap)} digits")
    demand_two = exact.add(q_max, q_max)
    checks.ok(demand_two >= domains["qty"]["bound"], "two largest quantities exceed quantity capacity")

    out += [
        "| Calculation | Range source | Exact result or bound | Digits | Required behavior |",
        "| --- | --- | --- | --- | --- |",
        f"| Largest quantity × price | `qty`, `price` maxima | `{fmt(product)}` | {needed} | Exact; a 28-digit context gives `{fmt(lossy)}` |",
        f"| Expected line amount, half up | That product | `{fmt(half_up(product))}` | {digits(half_up(product))} | May exceed money capacity and is not reclassified (§5.5); it fails against any valid stated amount |",
        f"| Half-cent carry at the largest quantity | `{fmt(q_max)}` × `{fmt(flip_price)}` | Exact `{fmt(flip_exact)}` gives `{fmt(flip_true)}` | {digits(flip_exact)} | A 28-digit context wrongly gives `{fmt(flip_lossy)}` |",
        f"| Any product that can match a valid stated amount | Below 10^{domains['amount']['exponent']}, scale {product_scale} | At most {within_stated} digits | {within_stated} | A 28-digit context cannot change this `line_arithmetic` decision; beyond this range the line fails either way |",
        f"| Largest clean line near stated capacity | `{fmt(q_max)}` × `{fmt(passing_price)}` | `{fmt(passing)}` | {digits(passing)} | `line_arithmetic` passes against that stated amount |",
        f"| Redundant trailing zeros at the maxima | `{fmt(padded_q)}` × `{fmt(padded_p)}` | Same value as the largest product | {needed} after normalizing | Scale by value first: unnormalized, these trip a 31-digit strict context though the result is exact |",
        f"| Smallest valid product | `{fmt(q_min)}` × `{fmt(p_min)}` | `{fmt(smallest)}` gives `{fmt(half_up(smallest))}` | {digits(smallest)} | Passes against stated `0.00` |",
        f"| Total at the per-invoice line cap | ({max_lines} + 2) × largest money | `{fmt(total_at_cap)}` | {digits(total_at_cap)} | Exact, and compared with a stated total |",
        f"| Demand from two largest quantities | 2 × `{fmt(q_max)}` | `{fmt(demand_two)}` | {digits(demand_two)} | Exceeds `qty` capacity, stays exact, and is not `out_of_range` (§5.5) |",
    ]

    boundary = (
        ("CB01", "qty", "999999999999.999", "present"),
        ("CB02", "qty", "1000000000000", "out_of_range"),
        ("CB03", "qty", "999999999999.9991", "excess_precision"),
        ("CB05", "price", "999999999999.9999", "present"),
        ("CB06", "price", "1000000000000.0000", "out_of_range"),
        ("CB07", "amount", "9999999999999999.99", "present"),
        ("CB08", "amount", "10000000000000000.00", "out_of_range"),
    )
    for name, kind, raw, expected in boundary:
        checks.ok(classify(raw, kind, domains)[0] == expected, f"{name} classification")
    return out


# ---------------------------------------------------------------- generation and delivery checks


def run(args: list[str], *, cwd: Path = ROOT, check: bool = True) -> subprocess.CompletedProcess:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    return subprocess.run(args, cwd=cwd, env=env, text=True, capture_output=True, check=check)


def slug(heading: str) -> str:
    text = re.sub(r"[`*]", "", heading.strip().lower())
    return re.sub(r"[^\w\- ]", "", text).replace(" ", "-")


def check_links(checks: Checks) -> int:
    count = 0
    for path in (NOTE, REPORT, TASK, INDEX):
        if not path.exists():
            continue
        text = path.read_text(encoding="utf-8")
        references = dict(re.findall(r"^\[([\w-]+)\]: (\S+)$", text, re.MULTILINE))
        used = set(re.findall(r"\]\[([\w-]+)\]", text))
        checks.ok(used <= set(references), f"{path.name} undefined references {used - set(references)}")
        checks.ok(set(references) <= used, f"{path.name} unused references {set(references) - used}")
        for link in re.findall(r"\]\(([^)\s]+)\)", text) + list(references.values()):
            if link.startswith(("http://", "https://", "mailto:")):
                continue
            count += 1
            target, _, anchor = link.partition("#")
            resolved = (path.parent / target).resolve() if target else path
            checks.ok(resolved.exists(), f"{path.name} broken link {link}")
            if anchor and resolved.exists() and resolved.suffix == ".md":
                headings = re.findall(r"^#+ (.+)$", resolved.read_text(encoding="utf-8"), re.MULTILINE)
                checks.ok(anchor in {slug(h) for h in headings}, f"{path.name} broken anchor {link}")
    return count


def check_delivery(checks: Checks) -> None:
    render = run([sys.executable, "scripts/render_backlog.py", "--check"], check=False)
    checks.ok(render.returncode == 0, f"backlog check: {render.stdout}{render.stderr}")
    stories = json.loads(BACKLOG.read_text(encoding="utf-8"))["stories"]
    story = next(s for s in stories if s["id"] == "xSyncrAI-048")
    checks.ok(story["status"] == "To Do", "048 must stay To Do")
    checks.ok("xSyncrAI-047" in story["depends_on"], "048 must depend on 047")
    gate = next(s for s in stories if s["id"] == "xSyncrAI-047")
    checks.ok(gate["status"] != "Done", "047 is Done, so the blocked statement is stale")
    task = TASK.read_text(encoding="utf-8")
    checks.ok("| Status | To Do |" in task, "task status must be To Do")
    checks.ok("blocks implementation" in task, "task must record the 047 block")
    checks.ok("does not satisfy 048 acceptance" in task, "task must record the acceptance limit")
    row = next(line for line in INDEX.read_text(encoding="utf-8").splitlines() if line.startswith("| [xSyncrAI-048]"))
    checks.ok("| To Do |" in row, "index row must be To Do")

    if run(["git", "rev-parse", "--is-inside-work-tree"], check=False).returncode:
        return
    merge_base = run(["git", "merge-base", "HEAD", "origin/main"], check=False).stdout.strip() or "HEAD"
    tracked = run(["git", "diff", "--name-only", merge_base]).stdout.split()
    untracked = run(["git", "ls-files", "--others", "--exclude-standard"]).stdout.split()
    changed = set(tracked) | set(untracked)
    checks.ok(changed <= ALLOWED_CHANGES, f"changes outside the preparation scope: {sorted(changed - ALLOWED_CHANGES)}")
    exclusions = [f":(exclude){name}" for name in WHITESPACE_EXEMPT]
    diff = run(["git", "diff", "--check", merge_base, "--", ".", *exclusions], check=False)
    checks.ok(diff.returncode == 0, f"whitespace: {diff.stdout}")
    for name in untracked:
        if name in ALLOWED_CHANGES and name not in WHITESPACE_EXEMPT:
            result = run(["git", "diff", "--no-index", "--check", "/dev/null", name], check=False)
            checks.ok(not result.stdout.strip(), f"whitespace: {result.stdout}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write-report", action="store_true", help="rewrite validation-report.md from this run")
    options = parser.parse_args()
    checks = Checks()
    domains = parse_domains()

    with tempfile.TemporaryDirectory(prefix="xs048-validate-") as temporary:
        base = Path(temporary)
        data = {}
        for key, dataset in (("v01", "v0.1"), ("v02", "v0.2")):
            out = base / key
            run([sys.executable, "-m", "synthetic", "generate", "--dataset", dataset, "--out", str(out)])
            verified = run([sys.executable, "-m", "synthetic", "verify", "--dataset", dataset, "--out", str(out)])
            checks.ok("verified" in verified.stdout, f"{dataset} golden digests: {verified.stdout}")
            data[key] = Dataset(key, out)
        rendered = {}
        for key, dataset in (("v01", "v0.1"), ("v02", "v0.2")):
            rendered[key] = base / f"rendered-{key}"
            run(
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
                ]
            )

        focused, _ = focused_record(data, domains)
        compare_selected(data, domains, checks)
        r1_detail, r1_summary, r1_facts = r1_inventory(data, rendered, checks)
        pending_render_checks(data, rendered, checks)
        boundaries = decimal_boundaries(domains, checks)

        spans = json.loads((rendered["v02"] / "evaluation/labels/csv/DC90.json").read_text(encoding="utf-8"))
        text = json.dumps(spans["checks"]["lines"]["1"]["unit_price_vs_po"]["citations"])
        checks.ok("$215.00" in text and "$199.00" in text, "DC90 spans")
        hostile = json.loads((rendered["v02"] / "evaluation/labels/pdf_real/DC93.json").read_text(encoding="utf-8"))
        checks.ok(
            "char_start" not in json.dumps(hostile["checks"]["lines"]["1"]["unit_price_vs_po"]["citations"]),
            "DC93 cites a message",
        )

    report = [
        "# xSyncrAI-048 validation record",
        "",
        "Generated by [`validate_preparation.py`](validate_preparation.py); do not edit by hand. Figures below come from raw generated CSV cells and the delivered migration, not from labels. `ABSENT` and `INVALID` inputs are never defaulted, rounded, or replaced.",
        "",
        "## Independent recomputation of absent and invalid inputs",
        "",
        *focused,
        "",
        "## R1 summary: effect of each `required_fields` reading",
        "",
        *r1_summary,
        "",
        "## R1 inventory by path, scope, and raw link state",
        "",
        "Raw state comes from CSV cells on the CSV path, and from the 017 document source on PDF paths. Link-check results are authored labels. Scopes with a present, confirmed link are omitted. Pending-render entries carry no result, so they are not observations.",
        "",
        *r1_detail,
        "",
        "## Known-value controls: `required_fields` already unavailable",
        "",
        "These results do not depend on R1. Only DC61's line differs in code, because `record_structure` governs it (D16 item 5).",
        "",
        *r1_facts["known_value"],
        "",
        "## Decimal boundaries",
        "",
        *boundaries,
        "",
    ]
    rendered_report = "\n".join(report)
    if options.write_report:
        REPORT.write_text(rendered_report, encoding="utf-8")
    checks.ok(
        REPORT.exists() and REPORT.read_text(encoding="utf-8") == rendered_report,
        "validation-report.md is stale; rerun with --write-report",
    )

    note = NOTE.read_text(encoding="utf-8")
    for line in [*focused, *r1_summary, *boundaries]:
        if line.startswith("| ") and not line.startswith("| ---"):
            checks.ok(line in note, f"note lacks report row: {line[:90]}")
    for name, digest in PRESERVED.items():
        checks.ok(
            hashlib.sha256((HERE / name).read_bytes()).hexdigest() == digest, f"{name} changed; it must be preserved"
        )
    section = note[note.index("## 4. Acceptance scenarios") : note.index("## 5. ")]
    named = set(re.findall(r"DC\d\d", section))
    for first, last in re.findall(r"DC(\d\d)–DC(\d\d)", section):
        named |= {f"DC{n:02d}" for n in range(int(first), int(last) + 1)}
    named -= {f"DC{n:02d}" for n in range(2, 14)}  # DB1 batch context in scenario 1
    checks.ok(named == set(SELECTED), f"scenario cases differ: {sorted(named ^ set(SELECTED))}")
    checks.ok(f"{len(SELECTED)} of the 99" in note, "selected-case count in the note")
    for figure in (
        "99.9999",
        "0.12500",
        "14600.00",
        "14700.00",
        "8650.00",
        "7525.00",
        "6160.00",
        "4950.00",
        "4140.00",
        "5100.00",
        "4160.00",
        "7950.00",
        "2820.00",
        "3430.00",
        "5500.00",
        "6750.00",
    ):
        checks.ok(figure in note, f"note lacks {figure}")

    # A direct-dependency fact only. Unchanged bytes and an absent digest do not show that unseen sealed labels are
    # compatible with a changed contract, so this says nothing about semantic compatibility.
    seal_source = (ROOT / "synthetic/heldout/seal.py").read_text(encoding="utf-8")
    for digest_name in ('"templates":', '"manifest":', '"development_catalogue":', '"heldout_catalogue":'):
        checks.ok(digest_name in seal_source, f"public seal digest block no longer names {digest_name}")
    public_tooling = list((ROOT / "synthetic/heldout").glob("*.py")) + [
        ROOT / "synthetic/adversarial/tests/test_isolation_preservation.py"
    ]
    for source in public_tooling:
        checks.ok(
            "xSyncrAI-Fixture-Contract" not in source.read_text(encoding="utf-8"),
            f"{source.name} now references the contract directly; revisit the direct-dependency statement",
        )

    links = check_links(checks)
    check_delivery(checks)

    print(
        f"{checks.total} assertions, {len(checks.failures)} failures; {len(SELECTED)} selected cases; {links} local links"
    )
    for failure in checks.failures:
        print(f"FAIL {failure}")
    return 1 if checks.failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
