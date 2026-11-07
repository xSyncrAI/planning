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
import json
import os
import re
import subprocess
import sys
import tempfile
from collections import defaultdict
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
}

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
        self.cache: dict[str, dict] = {}

    def label(self, case: str) -> dict:
        return json.loads((self.root / "evaluation/labels" / f"{case}.json").read_text(encoding="utf-8"))

    def batch_label(self, batch: str) -> dict:
        return json.loads((self.root / "evaluation/batches" / f"{batch}.json").read_text(encoding="utf-8"))

    def rows(self, batch: str) -> dict[str, list[dict]]:
        """Raw CSV rows of the batch's initial composition, tagged with their location."""
        if batch in self.cache:
            return self.cache[batch]
        plan = self.plan[batch]
        rows: dict[str, list[dict]] = defaultdict(list)
        initial = {ref: o["occurrence_key"] for ref, o in plan["occurrences"].items() if not o.get("introduced_by")}
        for ref, occurrence in sorted(initial.items()):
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
        self.cache[batch] = rows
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
        invoices = self.rows(batch)["invoices"]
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


def recompute_po_lines(data: Dataset, batch: str, domains: dict, exclude_cases: tuple[str, ...] = ()) -> dict:
    """Recompute §12 demand, limits, and results for every PO line in a batch."""
    rows = data.rows(batch)
    suppliers = {r["supplier_id"] for r in rows["suppliers"]}
    po_lines = {(r["po_number"], r["po_line_number"]): r for r in rows["purchase_orders"]}

    receipts: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows["receipts"]:
        receipts[(row["receipt_id"], row["receipt_line_id"])].append(row)
    limits: dict = defaultdict(lambda: Decimal(0))
    untrustworthy = set()
    contributing = defaultdict(list)
    columns = ("receipt_date", "supplier_id", "po_number", "po_line_number", "item_code", "received_quantity", "unit")
    for key, group in receipts.items():
        target = (group[0]["po_number"], group[0]["po_line_number"])
        if len({tuple(r[c] for c in columns) for r in group}) > 1:  # §7.2 conflict
            untrustworthy.add(target)
            continue
        row = group[0]  # §7.2 identical rows count once
        reference = po_lines.get(target)
        if (
            not reference
            or row["supplier_id"] != reference["supplier_id"]
            or row["item_code"] != reference["item_code"]
            or row["unit"] != reference["unit"]
        ):
            untrustworthy.add(target)
            continue
        limits[target] += Decimal(row["received_quantity"])
        contributing[target].append(f"{key[0]}/{key[1]}={row['received_quantity']}")

    records = defaultdict(list)
    for row in rows["invoices"]:
        records[(row["_document"], row["source_invoice_record_id"])].append(row)
    excluded = set()
    for case in exclude_cases:
        located = data.case_rows(case)[0]
        excluded.add((located["_document"], located["source_invoice_record_id"]))

    confirmed = defaultdict(lambda: Decimal(0))
    potential = defaultdict(lambda: Decimal(0))
    unbounded = set()
    batch_scope = False
    for key, group in records.items():
        if key in excluded:
            continue
        for row in group:
            quantity_class, quantity = classify(row["quantity"], "qty", domains)
            supplier = row["supplier_id"]
            if supplier not in suppliers:
                batch_scope = True
                continue
            target = (row["po_number"], row["po_line_number"])
            if target in po_lines and po_lines[target]["supplier_id"] == supplier:
                unit_ok = row["unit"] == po_lines[target]["unit"]
                if quantity_class == "present" and unit_ok:
                    confirmed[target] += quantity
                else:
                    unbounded.add(target)
                continue
            item = row["item_code"]
            candidates = [
                k for k, r in po_lines.items() if r["supplier_id"] == supplier and (not item or r["item_code"] == item)
            ]
            for candidate in candidates:
                if quantity_class == "present":
                    potential[candidate] += quantity
                else:
                    unbounded.add(candidate)

    def evaluate(target, limit):  # §12.4
        if limit is None:
            return UNABLE
        if confirmed[target] > limit:
            return "fail"
        if batch_scope or target in unbounded:
            return UNABLE
        return "pass" if confirmed[target] + potential[target] <= limit else UNABLE

    results = {}
    for target, reference in po_lines.items():
        receipt_limit = None if target in untrustworthy else limits[target]
        ordered = Decimal(reference["ordered_quantity"])
        results[target] = {
            "confirmed": confirmed[target],
            "potential": potential[target],
            "received": receipt_limit,
            "ordered": ordered,
            "coverage": evaluate(target, receipt_limit),
            "ceiling": evaluate(target, ordered),
            "receipts": sorted(contributing[target]),
        }
    return results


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
METRICS = {
    ("DC55", "1", "price_variance"): ("0.0001", "0.00"),
    ("DC55", "1", "invoice_value"): ("100.0001", "100.00"),
    ("DC57", "1", "unsupported_quantity_value"): ("0.001", "0.00"),
    ("DC74", "1", "unsupported_quantity_value"): ("2200", "2200.00"),
    ("DC75", "1", "unsupported_quantity_value"): ("3450", "3450.00"),
    ("DC70", "1", "price_variance"): ("400", "400.00"),
    ("DC70", "2", "unsupported_quantity_value"): ("3000", "3000.00"),
    ("DC71", "1", "price_variance"): ("300", "300.00"),
    ("DC90", "1", "price_variance"): ("350", "350.00"),
    ("DC91", "1", "price_variance"): ("280", "280.00"),
    ("DC92", "1", "price_variance"): ("220", "220.00"),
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


def compare_selected(data: dict[str, Dataset], domains: dict, checks: Checks) -> None:
    """Recompute from raw cells first; labels are compared only afterwards."""
    check_raw_inputs(data, domains, checks)
    registry: dict[str, list[tuple[str, dict]]] = defaultdict(list)
    for case in SELECTED:
        dataset = dataset_of(data, case)
        batch = dataset.label(case)["identity"]["batch"]
        for row in dataset.rows(batch)["invoices"]:
            registry[f"{dataset.version}:{batch}"].append((case, row))
    for case, (outcome, not_passing) in SELECTED.items():
        dataset = dataset_of(data, case)
        rows = dataset.case_rows(case)
        lines = recompute_lines(rows, domains)
        total = recompute_total(rows, domains)
        batch = dataset.label(case)["identity"]["batch"]
        po_rows = {(r["po_number"], r["po_line_number"]): r for r in dataset.rows(batch)["purchase_orders"]}

        label = dataset.label(case)
        checks.ok(label["initial_outcome"] == outcome, f"{case} outcome {label['initial_outcome']}")
        got = {}
        for name, check in label["checks"]["invoice"].items():
            if check.get("result") != "pass":
                got[("inv", name)] = (check["result"], check.get("code"))
        for number, scoped in label["checks"]["lines"].items():
            for name, check in scoped.items():
                if check.get("result") != "pass":
                    got[(f"L{number}", name)] = (check["result"], check.get("code"))
        checks.ok(got == not_passing, f"{case} non-passing {got}")

        for line in lines:
            check = label["checks"]["lines"][line["number"]]["line_arithmetic"]
            if line["arithmetic"] in ("pass", "fail"):
                checks.ok(
                    check["result"] == line["arithmetic"], f"{case} L{line['number']} arithmetic differs from raw"
                )
                compared = check.get("compared")
                checks.ok(compared, f"{case} L{line['number']} label has no compared values")
                if compared:
                    checks.ok(
                        Decimal(compared["expected_line_amount"]["exact"]) == line["expected"], f"{case} expected"
                    )
                    checks.ok(Decimal(compared["stated_line_amount"]["exact"]) == line["amount"][1], f"{case} stated")
            else:
                checks.ok(check["result"] == UNABLE, f"{case} L{line['number']} should be unable")
            target = (line["raw"]["po_number"], line["raw"]["po_line_number"])
            price_check = label["checks"]["lines"][line["number"]]["unit_price_vs_po"]
            if target in po_rows and line["raw"]["supplier_id"] and line["price"][0] == "present":
                reference = po_rows[target]
                if line["raw"]["unit"] == reference["unit"]:
                    expected = "pass" if line["price"][1] == Decimal(reference["unit_price"]) else "fail"
                    checks.ok(price_check["result"] == expected, f"{case} L{line['number']} price differs from raw")
        total_check = label["checks"]["invoice"]["invoice_total_arithmetic"]
        if total["expected"] is None:
            checks.ok(total_check["result"] == UNABLE, f"{case} total should be unable")
        else:
            checks.ok(total_check["result"] == total["result"], f"{case} total differs from raw")
            compared = total_check.get("compared")
            checks.ok(compared, f"{case} total label has no compared values")
            if compared:
                checks.ok(Decimal(compared["expected_total"]["exact"]) == total["expected"], f"{case} total")

        head = rows[0]
        same = [
            c
            for c, r in registry[f"{dataset.version}:{batch}"]
            if c != case
            and head["supplier_id"]
            and r["supplier_id"] == head["supplier_id"]
            and r["invoice_number"] == head["invoice_number"]
            and r["source_invoice_record_id"] != head["source_invoice_record_id"]
        ]
        duplicate = label["checks"]["invoice"]["duplicate_detection"]["result"]
        if not head["supplier_id"]:
            checks.ok(duplicate == UNABLE, f"{case} duplicate should be unable")
        else:
            checks.ok(duplicate == ("fail" if same else "pass"), f"{case} duplicate differs from raw")

    for case in NO_ISSUE_OBJECT_BLOCKED:
        label = dataset_of(data, case).label(case)
        checks.ok(label["issues"] == [], f"{case} has a case-level issue object")
        checks.ok(label["initial_outcome"] == REVIEW, f"{case} should stay in review")
    for case in ("DC85", "DC86"):
        identity = dataset_of(data, case).label(case)["checks"]["invoice"]["supplier_identity"]
        checks.ok(identity["result"] == UNABLE and identity["code"] == "supplier_unresolved", f"{case} identity")

    for (version, batch), expected in PO_LINES.items():
        computed = recompute_po_lines(data[version], batch, domains)
        labels = data[version].batch_label(batch)["po_lines"]
        for key, (coverage, ceiling, confirmed, potential, received, ordered) in expected.items():
            seeded = tuple(labels[key]["po_line_key"].rsplit("/", 1))
            raw = computed[seeded]
            where = f"{batch} {key}"
            checks.ok(raw["coverage"] == coverage, f"{where} raw coverage {raw['coverage']}")
            checks.ok(raw["ceiling"] == ceiling, f"{where} raw ceiling {raw['ceiling']}")
            checks.ok(raw["confirmed"] == Decimal(confirmed), f"{where} raw confirmed {raw['confirmed']}")
            checks.ok(raw["potential"] == Decimal(potential), f"{where} raw potential {raw['potential']}")
            checks.ok(raw["ordered"] == Decimal(ordered), f"{where} raw ordered")
            checks.ok(
                (raw["received"] is None and received is None) or raw["received"] == Decimal(received or "0"),
                f"{where} raw received {raw['received']}",
            )
            label = labels[key]
            checks.ok(label["receipt_coverage"]["result"] == coverage, f"{where} label coverage")
            checks.ok(label["po_quantity_ceiling"]["result"] == ceiling, f"{where} label ceiling")
            cov = label["receipt_coverage"]["compared"]
            checks.ok(Decimal(cov["confirmed_demand"]["exact"]) == Decimal(confirmed), f"{where} label demand")
            checks.ok(Decimal(cov["potential_demand"]["exact"]) == Decimal(potential), f"{where} label potential")
            checks.ok(
                (cov["limit"] is None and received is None)
                or (cov["limit"] is not None and Decimal(cov["limit"]["exact"]) == Decimal(received)),
                f"{where} label limit",
            )

    for (case, line, metric), (exact, display) in METRICS.items():
        value = dataset_of(data, case).label(case)["metrics"][line][metric]
        checks.ok(Decimal(value["exact"]) == Decimal(exact) and value["display"] == display, f"{case} {metric} {value}")

    # A rule input with the rejected record gone, without any state transition (AS17).
    after = recompute_po_lines(data["v02"], "DB23", domains, exclude_cases=("DC78",))
    seeded = tuple(data["v02"].batch_label("DB23")["po_lines"]["P76/1"]["po_line_key"].rsplit("/", 1))
    checks.ok(
        after[seeded]["confirmed"] == 60 and after[seeded]["coverage"] == "pass", "DC78 removal should give 60, pass"
    )

    # Grouping and case-sensitivity facts for scenario 9.
    v02 = data["v02"]
    numbers = {
        c: v02.label(c)["fields"]["invoice_number"]["value"] for c in ("DC79", "DC80", "DC81", "DC82", "DC83", "DC84")
    }
    suppliers = {c: v02.case_rows(c)[0]["supplier_id"] for c in numbers}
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


def required_fields_impact(data: dict[str, Dataset], checks: Checks) -> list[str]:
    """Find every development case with a blank link field whose labels pass required_fields."""
    out = [
        "| Dataset | Cases with a blank link field | `required_fields` at the invoice scope | Labeled outcome |",
        "| --- | --- | --- | --- |",
    ]
    for version, dataset in sorted(data.items()):
        hits = []
        for path in sorted((dataset.root / "evaluation/labels").glob("*.json")):
            label = json.loads(path.read_text(encoding="utf-8"))
            fields = label.get("fields") or {}
            if "lines" not in fields or "invoice" not in label.get("checks", {}):
                continue
            if "required_fields" not in label["checks"]["invoice"]:
                continue
            blank = any(fields.get(k, {}).get("class") == "missing" for k in ("supplier_id", "po_number"))
            blank = blank or any(
                x.get("po_line_number", {}).get("class") == "missing" for x in fields["lines"].values()
            )
            if not blank:
                continue
            case = label["identity"]["plan_id"]
            hits.append(case)
            checks.ok(
                label["checks"]["invoice"]["required_fields"]["result"] == "pass", f"{case} required_fields not pass"
            )
            checks.ok(label["initial_outcome"] == REVIEW, f"{case} should not clear")
            links = [label["checks"]["invoice"].get(k, {}).get("result") for k in ("supplier_identity", "po_link")]
            links += [x.get("po_line_link", {}).get("result") for x in label["checks"]["lines"].values()]
            checks.ok(any(r != "pass" for r in links), f"{case} has no blocking link check")
        out.append(f"| {version.replace('v0', 'v0.')} | {', '.join(hits)} ({len(hits)}) | `pass` | `awaiting_review` |")
        checks.ok(hits, f"{version} impact list empty")
    return out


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
    diff = run(["git", "diff", "--check", merge_base], check=False)
    checks.ok(diff.returncode == 0, f"whitespace: {diff.stdout}")
    for name in untracked:
        if name in ALLOWED_CHANGES:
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
        rendered = base / "rendered"
        run(
            [
                sys.executable,
                "-m",
                "synthetic.render",
                "generate",
                "--dataset",
                "v0.2",
                "--source",
                str(base / "v02"),
                "--out",
                str(rendered),
            ]
        )

        focused, _ = focused_record(data, domains)
        compare_selected(data, domains, checks)
        impact = required_fields_impact(data, checks)
        boundaries = decimal_boundaries(domains, checks)

        spans = json.loads((rendered / "evaluation/labels/csv/DC90.json").read_text(encoding="utf-8"))
        text = json.dumps(spans["checks"]["lines"]["1"]["unit_price_vs_po"]["citations"])
        checks.ok("$215.00" in text and "$199.00" in text, "DC90 spans")
        hostile = json.loads((rendered / "evaluation/labels/pdf_real/DC93.json").read_text(encoding="utf-8"))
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
        "## Blank link fields whose labels pass `required_fields`",
        "",
        *impact,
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
    for line in report:
        if (
            line.startswith("| ")
            and not line.startswith("| ---")
            and line not in note
            and not any(
                line.startswith(h)
                for h in ("| Case, line", "| Case |", "| Case context", "| Dataset", "| Domain", "| Calculation")
            )
        ):
            checks.ok(False, f"note lacks report row: {line[:90]}")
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
