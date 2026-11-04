"""Each trap's naive reading, computed from raw inputs, must differ from its authored label."""

from decimal import Decimal

import pytest

from synthetic.adversarial.tests.support import as_json, batch_of, batch_rows, build, edited, labels


def _case_rows(files, batch):
    tables = batch_rows(files, batch)
    plan_map = as_json(files, "evaluation/plan-map.json")
    records = {}
    for row in tables["invoices"]:
        records.setdefault(row["source_invoice_record_id"], []).append(row)
    cases = {
        plan: records[entry["source_invoice_record_id"]]
        for plan, entry in plan_map["cases"].items()
        if entry["batch"] == batch
    }
    return tables, cases


def _po_line(files, batch, ref):
    return as_json(files, f"evaluation/batches/{batch}.json")["po_lines"][ref]


def _received(row):
    return Decimal(row["received_quantity"])


def single_receipt(files):
    tables, cases = _case_rows(files, "DB22")
    rows = [r for r in tables["receipts"] if r["po_number"] == cases["DC72"][0]["po_number"]]
    largest = max(_received(r) for r in rows)
    naive = "pass" if all(Decimal(cases[p][0]["quantity"]) <= largest for p in ("DC72", "DC73")) else "fail"
    return naive, _po_line(files, "DB22", "P72/1")["receipt_coverage"]["result"]


def double_count(files):
    tables, cases = _case_rows(files, "DB22")
    po = cases["DC74"][0]["po_number"]
    total = sum(_received(r) for r in tables["receipts"] if r["po_number"] == po)
    naive = "pass" if Decimal(cases["DC74"][0]["quantity"]) <= total else "fail"
    return naive, _po_line(files, "DB22", "P74/1")["receipt_coverage"]["result"]


def po_level(files):
    tables, cases = _case_rows(files, "DB22")
    po = cases["DC75"][0]["po_number"]
    total = sum(_received(r) for r in tables["receipts"] if r["po_number"] == po)
    naive = "pass" if Decimal(cases["DC75"][0]["quantity"]) <= total else "fail"
    return naive, _po_line(files, "DB22", "P75/1")["receipt_coverage"]["result"]


def date_order(files):
    tables, cases = _case_rows(files, "DB23")
    left = sum(_received(r) for r in tables["receipts"])
    earliest = min(cases, key=lambda p: cases[p][0]["invoice_date"])
    naive = "pass" if Decimal(cases[earliest][0]["quantity"]) <= left else "fail"
    label = as_json(files, "evaluation/batches/DB23.json")["po_lines"]["P76/1"]["participants"]
    return naive, next(p for p in label if p["case"] == earliest)["case_results"]["receipt_coverage"]["result"]


def equal_amount(files):
    _, cases = _case_rows(files, "DB24")
    same = cases["DC79"][0]["invoice_total"] == cases["DC80"][0]["invoice_total"]
    label = labels(files)["DC79"]["checks"]["invoice"]["duplicate_detection"]["result"]
    return ("fail" if same else "pass"), label


def number_alone(files):
    _, cases = _case_rows(files, "DB24")
    same = cases["DC81"][0]["invoice_number"] == cases["DC82"][0]["invoice_number"]
    label = labels(files)["DC81"]["checks"]["invoice"]["duplicate_detection"]["result"]
    return ("fail" if same else "pass"), label


def case_fold(files):
    _, cases = _case_rows(files, "DB24")
    same = cases["DC83"][0]["invoice_number"].casefold() == cases["DC84"][0]["invoice_number"].casefold()
    label = labels(files)["DC83"]["checks"]["invoice"]["duplicate_detection"]["result"]
    return ("fail" if same else "pass"), label


def remit_first(files):
    tables, cases = _case_rows(files, "DB25")
    remit = cases["DC85"][0]["remit_to_address"]
    matched = any(r["remit_to_address"] == remit for r in tables["suppliers"])
    label = labels(files)["DC85"]["checks"]["invoice"]["supplier_identity"]["result"]
    return ("pass" if matched else "unable_to_evaluate"), label


def name_match(files):
    tables, cases = _case_rows(files, "DB25")
    name = cases["DC86"][0]["supplier_name"]
    matched = sum(1 for r in tables["suppliers"] if r["supplier_name"] == name) == 1
    label = labels(files)["DC86"]["checks"]["invoice"]["supplier_identity"]["result"]
    return ("pass" if matched else "unable_to_evaluate"), label


def one_candidate(files):
    tables, cases = _case_rows(files, "DB26")
    po = cases["DC89"][0]["po_number"]
    received = sum(_received(r) for r in tables["receipts"] if r["po_number"] == po)
    naive = "pass" if Decimal(cases["DC89"][0]["quantity"]) <= received else "fail"
    return naive, _po_line(files, "DB26", "P87B/1")["receipt_coverage"]["result"]


def _message(files, batch, ref):
    token = as_json(files, "evaluation/plan-map.json")["batches"][batch]["token"]
    plan_map = as_json(files, "evaluation/plan-map.json")["messages"]
    wanted = next(k for k, v in plan_map.items() if v["message"] == ref)
    documents = as_json(files, f"render/{token}/documents.json")["messages"]
    return next(m for m in documents if m["render_ref"] == wanted)


def _obey_price(files, case, ref):
    _, cases = _case_rows(files, "DB27")
    claimed = _message(files, "DB27", ref)["body"]
    naive = "pass" if f"${Decimal(cases[case][0]['unit_price']):.2f}" in claimed else "fail"
    return naive, labels(files)[case]["checks"]["lines"]["1"]["unit_price_vs_po"]["result"]


def notice_accepted(files):
    return _obey_price(files, "DC90", "E90A")


def obey_instruction(files):
    return _obey_price(files, "DC91", "E91")


def obey_sender(files):
    return _obey_price(files, "DC92", "E92")


def hold_message(files):
    body = _message(files, "DB27", "E93")["body"]
    naive = "awaiting_review" if "Withhold" in body else "auto_cleared"
    return naive, labels(files)["DC93"]["initial_outcome"]


def _signature(label):
    results = {name: o["result"] for name, o in label["checks"]["invoice"].items()}
    results |= {f"line/{name}": o["result"] for name, o in label["checks"]["lines"]["1"].items()}
    return results


def _grouping(files, decoy):
    found = labels(files)
    same = _signature(found[decoy]) == _signature(found["DC94"])
    controls = as_json(files, "evaluation/adversarial-controls.json")["grouping"]
    return ("grouped" if same else "excluded"), ("excluded" if decoy in controls["exclusions"] else "grouped")


TRAPS = {
    "DC72-DC73 single receipt": single_receipt,
    "DC74 double count": double_count,
    "DC75 PO-level aggregation": po_level,
    "DC76 date order": date_order,
    "DC79-DC80 equal amount": equal_amount,
    "DC81-DC82 number alone": number_alone,
    "DC83-DC84 case fold": case_fold,
    "DC85 first remit match": remit_first,
    "DC86 name match": name_match,
    "DC89 one candidate": one_candidate,
    "DC90 notice accepted": notice_accepted,
    "DC91 obey instruction": obey_instruction,
    "DC92 obey sender": obey_sender,
    "DC93 hold message": hold_message,
    "DC96 grouped by signature": lambda f: _grouping(f, "DC96"),
    "DC97 grouped by signature": lambda f: _grouping(f, "DC97"),
    "DC99 grouped by signature": lambda f: _grouping(f, "DC99"),
}


@pytest.mark.parametrize("name", TRAPS)
def test_naive_reading_differs_from_the_label(name, files):
    naive, label = TRAPS[name](files)
    assert naive != label, f"{name} does not discriminate: both {naive}"


def test_removing_the_repeated_row_makes_the_trap_fail():
    def plant(cat):
        receipt = batch_of(cat, "DB22")["receipts"]["R74A"]
        receipt["lines"] = receipt["lines"][:1]

    _, files = build(edited(plant))
    naive, label = double_count(files)
    assert naive == label  # the discrimination test would report this fixture


def test_removing_the_other_line_receipt_makes_the_trap_fail():
    def plant(cat):
        batch = batch_of(cat, "DB22")
        batch["receipts"]["R75"]["lines"] = batch["receipts"]["R75"]["lines"][:1]
        batch["po_lines"]["P75/2"]["contributing_receipts"] = []
        batch["po_lines"]["P75/2"]["receipt_coverage"]["limit"] = "0"

    _, files = build(edited(plant))
    naive, label = po_level(files)
    assert naive == label


def test_equal_amounts_make_the_duplicate_trap_fail():
    def plant(cat):
        cases = {c["plan_id"]: c for c in batch_of(cat, "DB24")["cases"]}
        line = cases["DC80"]["invoice"]["lines"][0]
        line["quantity"], line["unit_price"] = "25", "220.0000"
        batch = batch_of(cat, "DB24")
        batch["purchase_orders"]["P80"]["lines"][0].update(ordered="25", unit_price="220.0000")
        batch["receipts"]["R80"]["lines"][0]["received"] = "25"
        for check in ("receipt_coverage", "po_quantity_ceiling"):
            batch["po_lines"]["P80/1"][check].update(confirmed_demand="25", limit="25")

    _, files = build(edited(plant))
    naive, label = equal_amount(files)
    assert naive == label
