"""Independent oracle: authored results, compared values and metrics re-derived from generated rows.

Each check recomputes from the runtime CSV rows (not from labels or templates) and compares with
what the templates authored. Several disposable seeds are used; no value is printed.
"""

import csv
import datetime
import io
import json
from decimal import ROUND_HALF_UP, Decimal

import pytest

from synthetic.build import Generator
from synthetic.heldout import catalogue as heldout_catalogue
from synthetic.heldout import checks, templates
from synthetic.heldout.plan import read_plan
from synthetic.heldout.tests.conftest import fresh_seed

SEEDS = 4


def generate(seed, dev):
    cat, private_map = heldout_catalogue.build(seed, read_plan(), dev["catalogue"])
    g = Generator(
        cat,
        split="held_out",
        reserved=dev["reserved"],
        windows=templates.WINDOWS,
        case_pattern=heldout_catalogue.CASE_PATTERN,
    )
    return g, g.generate(), private_map, cat


@pytest.fixture(scope="module", params=range(SEEDS))
def run(request, dev):
    return generate(fresh_seed(), dev)


def rows(files, name):
    out = []
    for path, data in files.items():
        if path.startswith("runtime/") and path.endswith(name):
            out += list(csv.DictReader(io.StringIO(data.decode(), newline="")))
    return out


def dec(text):
    return Decimal(text)


def invoice_rows(files):
    plan_map = json.loads(files["evaluation/plan-map.json"])
    by_doc = {}
    for path, data in files.items():
        if path.endswith("invoices.csv"):
            by_doc[path.split("/")[2]] = list(csv.DictReader(io.StringIO(data.decode(), newline="")))
    out = {}
    for case, meta in plan_map["cases"].items():
        records = [
            r
            for r in by_doc[meta["occurrence_key"]]
            if r["source_invoice_record_id"] == meta["source_invoice_record_id"]
        ]
        out[case] = records
    return out


def test_authored_results_match_independent_recomputation(run):
    _, files, _, _ = run
    labels = checks.labels_of(files)
    po = {(r["po_number"], r["po_line_number"]): r for r in rows(files, "purchase_orders.csv")}
    received = {}
    for r in rows(files, "receipts.csv"):
        received.setdefault((r["po_number"], r["po_line_number"]), []).append(dec(r["received_quantity"]))
    invoices = invoice_rows(files)
    for case, label in labels.items():
        for row in invoices[case]:
            key = (row["po_number"], row["po_line_number"])
            line = label["checks"]["lines"][row["line_number"]]
            price = line["unit_price_vs_po"]
            if key in po and row["unit_price"]:
                differs = dec(row["unit_price"]) != dec(po[key]["unit_price"])
                assert (price["result"] == "fail") == differs
                if differs:
                    assert price["code"] == "price_mismatch"
                    variance = (dec(row["unit_price"]) - dec(po[key]["unit_price"])) * dec(row["quantity"])
                    metrics = label["metrics"][row["line_number"]]
                    assert dec(metrics["price_variance"]["exact"]) == variance
                    total = (dec(row["quantity"]) * dec(row["unit_price"])).quantize(Decimal("0.01"), ROUND_HALF_UP)
                    assert dec(metrics["invoice_value"]["exact"]) == total
        stated = dec(invoices[case][0]["invoice_total"])
        lines_sum = sum(dec(r["line_amount"]) for r in invoices[case])
        total_check = label["checks"]["invoice"]["invoice_total_arithmetic"]
        assert (total_check["result"] == "fail") == (stated != lines_sum)


def test_po_line_figures_and_shortfalls(run):
    _, files, _, _ = run
    po = {(r["po_number"], r["po_line_number"]): r for r in rows(files, "purchase_orders.csv")}
    received = {}
    for r in rows(files, "receipts.csv"):
        received.setdefault((r["po_number"], r["po_line_number"]), Decimal(0))
        received[(r["po_number"], r["po_line_number"])] += dec(r["received_quantity"])
    invoices = invoice_rows(files)
    labels = checks.labels_of(files)
    checked = 0
    for path in (p for p in files if p.startswith("evaluation/batches/")):
        for entry in json.loads(files[path])["po_lines"].values():
            key = tuple(entry["po_line_key"].rsplit("/", 1))
            coverage, ceiling = entry["receipt_coverage"], entry["po_quantity_ceiling"]
            assert dec(ceiling["compared"]["limit"]["exact"]) == dec(po[key]["ordered_quantity"])
            if coverage["compared"]["limit"] is not None:
                assert dec(coverage["compared"]["limit"]["exact"]) == received[key]
            confirmed = [p for p in entry["participants"] if p["demand_class"] == "confirmed"]
            demand = sum(dec(p["quantity"]) for p in confirmed)
            assert dec(coverage["compared"]["confirmed_demand"]["exact"]) == demand
            if confirmed and len(confirmed) == len(entry["participants"]):
                assert (coverage["result"] == "fail") == (demand > received[key])
                assert ceiling["result"] == ("fail" if demand > dec(po[key]["ordered_quantity"]) else "pass")
                if coverage["result"] == "fail":
                    shortfall = demand - received[key]
                    assert dec(entry["metrics"]["coverage_shortfall_quantity"]["exact"]) == shortfall
                    if len(confirmed) == 1:
                        part = confirmed[0]
                        row = next(r for r in invoices[part["case"]] if r["line_number"] == part["line"])
                        metric = labels[part["case"]]["metrics"][part["line"]]["unsupported_quantity_value"]
                        assert dec(metric["exact"]) == shortfall * dec(row["unit_price"])
            checked += 1
    assert checked >= 16


def test_scenario_specific_relations(run):
    g, files, private_map, cat = run
    labels = checks.labels_of(files)
    ids = private_map["ids"]
    scenario = {case: label["identity"]["scenario"] for case, label in labels.items()}
    invoices = invoice_rows(files)
    receipts = rows(files, "receipts.csv")
    for case, kind in scenario.items():
        if kind == "Clean partial receipts":
            (row,) = invoices[case]
            parts = [r for r in receipts if (r["po_number"], r["po_line_number"]) == (row["po_number"], "1")]
            assert len(parts) == 2 and sum(dec(r["received_quantity"]) for r in parts) == dec(row["quantity"])
        if kind == "Missing quantity":
            assert (
                invoices[case][0]["quantity"] == ""
                and labels[case]["fields"]["lines"]["1"]["quantity"]["value"] == "unknown"
            )
        if kind == "Missing PO":
            assert invoices[case][0]["po_number"] == "" and labels[case]["links"]["lines"]["1"]["candidates"] == []
        if kind in ("Duplicate, retained", "Duplicate, rejected"):
            assert labels[case]["checks"]["invoice"]["duplicate_detection"]["result"] == "fail"
    dups = [c for c, k in scenario.items() if k.startswith("Duplicate")]
    a, b = (invoices[c][0] for c in dups)
    assert (a["supplier_id"], a["invoice_number"]) == (b["supplier_id"], b["invoice_number"])
    assert a["invoice_date"] != b["invoice_date"]
    notice = next(m for b in cat["batches"] for m in b.get("messages", []) if m["ref"] == "XE1")
    effective = datetime.date.fromisoformat(notice["effective_date"])
    notice_case = notice["for"]
    assert datetime.date.fromisoformat(invoices[notice_case][0]["invoice_date"]) >= effective
    start, days = templates.WINDOWS["notice"]
    assert start + datetime.timedelta(days=days) <= effective
    po_dates = {r["po_number"]: r["po_date"] for r in rows(files, "purchase_orders.csv")}
    for records in invoices.values():
        if records[0]["po_number"] in po_dates and records[0]["invoice_date"]:
            assert po_dates[records[0]["po_number"]] < records[0]["invoice_date"]
    assert sorted(set(ids[c] for c in scenario)) == sorted(c["plan_id"] for c in read_plan()["cases"])


def test_values_are_new_and_vary_by_seed(dev):
    dev_sigs = {s for b in dev["catalogue"]["batches"] for s in heldout_catalogue.signatures(b).values()}
    seen = []
    for _ in range(3):
        _, _, _, cat = generate(fresh_seed(), dev)
        sigs = {s for b in cat["batches"] for s in heldout_catalogue.signatures(b).values()}
        assert not sigs & dev_sigs
        seen.append(sigs)
    assert seen[0] != seen[1] != seen[2]


def test_development_signature_copy_is_redrawn_then_refused(dev, monkeypatch):
    """A development catalogue that already contains this seed's first draw forces a redraw of every family."""
    seed = fresh_seed()
    _, _, _, cat = generate(seed, dev)
    first = {s for b in cat["batches"] for s in heldout_catalogue.signatures(b).values()}
    poisoned = json.loads(json.dumps(dev["catalogue"]))
    poisoned["batches"] = poisoned["batches"] + json.loads(json.dumps(cat["batches"]))
    redrawn = heldout_catalogue.build(seed, read_plan(), poisoned)[0]
    again = {s for b in redrawn["batches"] for s in heldout_catalogue.signatures(b).values()}
    assert not again & first
    monkeypatch.setattr(heldout_catalogue, "MAX_ATTEMPTS", 1)
    with pytest.raises(heldout_catalogue.CatalogueError, match="distinct from every development signature"):
        heldout_catalogue.build(seed, read_plan(), poisoned)
