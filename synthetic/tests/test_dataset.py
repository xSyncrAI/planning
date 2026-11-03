"""Manifest conformance, relationships, raw values, layout, identities, labels and oracle arithmetic."""

import hashlib
import json
import re

import pytest

from synthetic.contract import (
    INVOICE_CHECKS,
    INVOICE_COLUMNS,
    LINE_CHECKS,
    PO_COLUMNS,
    RECEIPT_COLUMNS,
    SUPPLIER_COLUMNS,
)
from synthetic.tests.support import (
    as_json,
    classify_numeric,
    dec,
    generate,
    half_up,
    manifest_table,
    parse_csv,
    runtime_index,
)

PATHS = {"CSV, PDF": ["csv", "pdf_real"], "CSV": ["csv"], "PDF (controlled)": ["pdf_controlled"]}


@pytest.fixture(scope="module")
def files():
    return generate()


@pytest.fixture(scope="module")
def labels(files):
    return {p.split("/")[-1][:-5]: json.loads(d) for p, d in files.items() if p.startswith("evaluation/labels/")}


@pytest.fixture(scope="module")
def batches(files):
    return {p.split("/")[-1][:-5]: json.loads(d) for p, d in files.items() if p.startswith("evaluation/batches/")}


# ----- manifest conformance -------------------------------------------------------
def test_cases_match_manifest_table(labels):
    rows = manifest_table("## 5. Development invoice cases", "ID")
    assert len(rows) == 69 and set(labels) == {r["ID"] for r in rows}
    for row in rows:
        identity = labels[row["ID"]]["identity"]
        assert identity["family"] == row["Family"], row["ID"]
        assert identity["batch"] == row["Batch"], row["ID"]
        assert identity["paths"] == PATHS[row["Paths"]], row["ID"]
        assert (identity["layout"] or "—") == row["Layout"], row["ID"]
        expected = row["Expected initial"].split("`")[1]
        assert labels[row["ID"]]["initial_outcome"] == expected, row["ID"]


def test_batches_match_manifest(batches):
    rows = manifest_table("## 4. Development batches", "Batch")
    assert sorted(batches) == sorted(r["Batch"] for r in rows) and len(rows) == 20


def test_counts(files, labels):
    dataset = as_json(files, "dataset.json")
    assert dataset["counts"] == {
        "batches": 20,
        "cases": 69,
        "csv_path_cases": 66,
        "families": 52,
        "initial_outcomes": {"auto_cleared": 13, "awaiting_review": 55},
    }
    assert labels["DC69"]["stage"] == "AS15"


def test_transcriptions_equal_manifest(files):
    steps = as_json(files, "evaluation/action-steps.json")
    assert steps["executed"] is False
    assert steps["steps"] == manifest_table("### 7.1 Development", "ID")
    assert steps["replays"] == [
        r for r in manifest_table("### 7.3 Sequences", "Replay") if not r["Replay"].startswith("HQ")
    ]
    assert steps["affected"] == [
        r for r in manifest_table("Stage labels follow contract", "Step") if not r["Step"].startswith("HA")
    ]
    assert as_json(files, "evaluation/assertions.json")["assertions"] == manifest_table(
        "## 8. Assertions (development)", "ID"
    )
    assert set(steps["inputs"]) == {f"AS{i:02d}" for i in range(1, 17)}


def test_case_assertion_links_match_manifest(files, labels):
    attached = {}
    for row in as_json(files, "evaluation/assertions.json")["assertions"]:
        for target in re.findall(r"DC\d\d", row["Attached to"]):
            attached.setdefault(target, set()).add(row["ID"])
    for plan, label in labels.items():
        assert set(label["assertions"]) == attached.get(plan, set()), plan


# ----- layout and raw values -----------------------------------------------------------
def test_csv_layout_and_record_numbers(files, labels):
    index = runtime_index(files)
    headers = {
        "suppliers.csv": SUPPLIER_COLUMNS,
        "purchase_orders.csv": PO_COLUMNS,
        "receipts.csv": RECEIPT_COLUMNS,
        "invoices.csv": INVOICE_COLUMNS,
    }
    for path, data in files.items():
        if path.endswith(".csv"):
            assert data.endswith(b"\r\n") and re.search(rb"(?<!\r)\n", data) is None, path
            assert not data.startswith(b"\xef\xbb\xbf"), path
            assert tuple(parse_csv(data)[0]) == headers[path.split("/")[-1]]
    checked = 0
    for plan, label in labels.items():
        if label["provenance_status"].get("csv") != "complete_csv":
            continue
        fields = dict(label["fields"])
        lines = fields.pop("lines")
        targets = [t for f in fields.values() if isinstance(f["provenance"], list) for t in f["provenance"]]
        targets += [
            t
            for line in lines.values()
            for f in line.values()
            if isinstance(f["provenance"], list)
            for t in f["provenance"]
        ]
        for target in targets:
            row = index[(target["document_key"], target["record_number"])]
            assert target["record_number"] >= 2
            assert row[target["column"]] == target["text_raw"], (plan, target)
            checked += 1
    assert checked > 1000


def _invoice_rows(files, labels, plan):
    """Rows of one case, located through the evaluation plan map and parsed independently."""
    case = as_json(files, "evaluation/plan-map.json")["cases"][plan]
    index = runtime_index(files)
    return [
        index[(case["document_key"], n)]
        for n in case["record_numbers"]
        if index[(case["document_key"], n)]["source_invoice_record_id"] == case["source_invoice_record_id"]
    ]


@pytest.mark.parametrize(
    "plan,column,raw",
    [
        ("DC66", "quantity", "1,000"),
        ("DC52", "quantity", "40.0001"),
        ("DC53", "unit_price", "33.33335"),
        ("DC67", "line_amount", "-50.00"),
        ("DC67", "invoice_total", "-50.00"),
        ("DC68", "currency", "EUR"),
        ("DC51", "quantity", "40.000"),
        ("DC62", "unit", "BOX"),
        ("DC64", "tax", ""),
        ("DC65", "invoice_date", ""),
        ("DC06", "quantity", ""),
        ("DC40", "invoice_number", ""),
    ],
)
def test_raw_inputs_verbatim(files, labels, plan, column, raw):
    rows = _invoice_rows(files, labels, plan)
    assert rows and all(r[column] == raw for r in rows)


def test_quoted_malformed_cell_bytes(files):
    assert any(b',"1,000",' in data for path, data in files.items() if path.endswith("invoices.csv"))


def test_structural_conflicts_present(files, labels):
    dc60 = _invoice_rows(files, labels, "DC60")
    assert len({r["invoice_date"] for r in dc60}) == 2
    dc61 = _invoice_rows(files, labels, "DC61")
    assert [r["line_number"] for r in dc61] == ["1", "1"]


def test_field_classes_match_independent_classifier(labels):
    for plan, label in labels.items():
        for line in label["fields"]["lines"].values():
            for field in ("quantity", "unit_price", "line_amount"):
                entry = line[field]
                raw = (
                    entry["provenance"][0]["text_raw"]
                    if isinstance(entry["provenance"], list)
                    else ("" if entry["provenance"] == "absent" else None)
                )
                if raw is None:
                    continue
                independent = classify_numeric(field, raw)
                if entry["class"] == "unsupported":
                    assert independent == "present", (plan, field)
                else:
                    assert entry["class"] == independent, (plan, field, raw)


# ----- relationships -----------------------------------------------------------------------
def test_shared_po_lines_only_where_declared(batches):
    participants = {}
    for b, data in batches.items():
        if not isinstance(data["po_lines"], dict) or "status" in data["po_lines"]:
            continue
        for ref, entry in data["po_lines"].items():
            cases = {p["case"] for p in entry["participants"] if p["demand_class"] != "unbounded"}
            participants[(b, ref)] = cases
    shared = {k: v for k, v in participants.items() if len(v) > 1}
    assert shared == {
        ("DB1", "P08/1"): {"DC08", "DC09"},
        ("DB1", "P11/1"): {"DC11", "DC12"},
        ("DB5", "P17/1"): {"DC17", "DC18"},
        ("DB6", "P19/1"): {"DC19", "DC20"},
        ("DB7", "P21/1"): {"DC21", "DC22"},
        ("DB10", "P27/1"): {"DC27", "DC28"},
        ("DB11", "P29/1"): {"DC29", "DC30"},
        ("DB12", "P31/1"): {"DC31", "DC32"},
        ("DB13", "P33/1"): {"DC33", "DC34"},
    }


def test_families_share_no_undeclared_identifiers(labels):
    by_family = {}
    for label in labels.values():
        supplier = label["fields"]["supplier_id"]["value"]
        number = label["fields"]["invoice_number"]["value"]
        po = label["fields"]["po_number"]["value"]
        by_family.setdefault(label["identity"]["family"], set()).update(v for v in (supplier, po) if v != "unknown")
        by_family[label["identity"]["family"]].add(("n", number))
    owners = {}
    for family, values in by_family.items():
        for value in values:
            if value in (("n", "unknown"),):
                continue
            owners.setdefault(value, set()).add(family)
    assert {v: f for v, f in owners.items() if len(f) > 1} == {}


def test_declared_receipts_and_relationships(files, labels, batches):
    index = runtime_index(files)
    p02 = batches["DB1"]["po_lines"]["P02/1"]
    assert [r["received"] for r in p02["contributing_receipts"]] == ["30", "20"]
    dc69 = labels["DC69"]["fields"]
    dc08 = labels["DC08"]["fields"]
    assert dc69["supplier_id"]["value"] == dc08["supplier_id"]["value"]
    assert dc69["po_number"]["value"] != dc08["po_number"]["value"]
    receipts = [r for (d, n), r in index.items() if "received_quantity" in r and n >= 2]
    po_rows = {
        (r["po_number"], r["po_line_number"]): r for (d, n), r in index.items() if "ordered_quantity" in r and n >= 2
    }
    mismatched = [
        r for r in receipts if po_rows[(r["po_number"], r["po_line_number"])]["supplier_id"] != r["supplier_id"]
    ]
    assert len(mismatched) == 1  # only DC63's declared relationship conflict
    for r in receipts:
        line = po_rows[(r["po_number"], r["po_line_number"])]
        assert (r["item_code"], r["unit"]) == (line["item_code"], line["unit"])


def test_duplicate_invoice_numbers_only_where_declared(labels):
    numbers = {}
    for plan, label in labels.items():
        number = label["fields"]["invoice_number"]["value"]
        if number != "unknown":
            numbers.setdefault(number, set()).add(plan)
    assert sorted(sorted(v) for v in numbers.values() if len(v) > 1) == [["DC08", "DC09"], ["DC43", "DC44"]]


# ----- identities -------------------------------------------------------------------------------
def test_ingestion_identities(files):
    occurrence_keys, key_pattern = [], re.compile(r"[a-z2-7]{26}")
    for path, data in files.items():
        if not path.endswith("ingestion.json"):
            continue
        token = path.split("/")[1]
        plan = json.loads(data)
        for occurrence in plan["occurrences"]:
            okey = occurrence["occurrence_key"]
            assert key_pattern.fullmatch(okey) and "\0" not in okey
            occurrence_keys.append(okey)
            documents = [f["document_key"] for f in occurrence["files"]]
            assert len(documents) == len(set(documents))
            for entry in occurrence["files"]:
                content = files[f"runtime/{token}/{okey}/{entry['file_name']}"]
                assert entry["bytes"] == len(content) and entry["sha256"] == hashlib.sha256(content).hexdigest()
    assert len(occurrence_keys) == len(set(occurrence_keys)) == 21


def test_dc69_late_occurrence(files):
    plan_map = as_json(files, "evaluation/plan-map.json")
    db1 = plan_map["batches"]["DB1"]
    assert db1["occurrences"]["O2"]["introduced_by"] == "AS10" and db1["occurrences"]["O2"]["submission_index"] == 1
    ingestion = as_json(files, f"runtime/{db1['token']}/ingestion.json")
    assert [o["deferred"] for o in ingestion["occurrences"]] == [False, True]
    assert [f["file_name"] for f in ingestion["occurrences"][0]["files"]] == [
        "suppliers.csv",
        "purchase_orders.csv",
        "receipts.csv",
        "invoices.csv",
    ]


def test_registry_complete(files):
    registry = as_json(files, "evaluation/registry.json")
    index = runtime_index(files)
    for column, kind in (
        ("supplier_id", "supplier_id"),
        ("po_number", "po_number"),
        ("receipt_id", "receipt_id"),
        ("item_code", "item_code"),
        ("invoice_number", "invoice_number"),
        ("source_invoice_record_id", "source_invoice_record_id"),
    ):
        values = {row[column] for (_, n), row in index.items() if n >= 2 and row.get(column)}
        assert values <= set(registry[kind]), column
    assert len(registry["corrected_invoice_number"]) == 1


# ----- labels: fail-closed completeness ----------------------------------------------------------------
def test_every_inventory_slot_explicit(labels, batches):
    for plan, label in labels.items():
        if label["checks"] == {
            "status": "pending_render",
            "owner": "xSyncrAI-018",
            "reason": "depends on controlled-extractor output",
        }:
            assert label["identity"]["paths"] == ["pdf_controlled"]
            continue
        assert set(label["checks"]["invoice"]) == set(INVOICE_CHECKS), plan
        for line, checks in label["checks"]["lines"].items():
            assert set(checks) == set(LINE_CHECKS), (plan, line)
            for observation in checks.values():
                assert observation["execution_state"] == "completed" and observation["result"]
    for b, data in batches.items():
        if b in ("DB4", "DB16"):
            assert data["po_lines"]["status"] == "pending_render"


def test_clean_case_labels(labels):
    dc01 = labels["DC01"]
    assert all(o["result"] == "pass" for o in dc01["checks"]["invoice"].values())
    assert all(o["result"] == "pass" for o in dc01["checks"]["lines"]["1"].values())
    assert dc01["issues"] == [] and dc01["initial_outcome"] == "auto_cleared"


def test_at23_and_at03_consistency(labels):
    line = labels["DC62"]["checks"]["lines"]["1"]
    assert line["po_line_link"]["result"] == "pass"
    assert (line["unit_compatibility"]["result"], line["unit_compatibility"]["category"]) == ("fail", "unsupported")
    assert line["unit_price_vs_po"]["result"] == "unable_to_evaluate"
    price = labels["DC04"]["checks"]["lines"]["1"]["unit_price_vs_po"]
    assert price["result"] == "fail" and labels["DC04"]["metrics"]["1"]["price_variance"]["display"] == "200.00"
    assert {"status": "pending_render", "target": "supplier notice E04 body span", "owner": "xSyncrAI-018"} in price[
        "citations"
    ]


def test_missing_field_provenance_absent(labels):
    field = labels["DC65"]["fields"]["invoice_date"]
    assert (field["value"], field["class"], field["provenance"]) == ("unknown", "missing", "absent")


def test_pdf_paths_marked_pending(labels):
    for label in labels.values():
        for path in label["identity"]["paths"]:
            if path.startswith("pdf"):
                assert label["provenance_status"][path] == {"status": "pending_render", "owner": "xSyncrAI-018"}


# ----- oracle arithmetic (verifies authored numbers only) -------------------------------------
def test_line_and_total_arithmetic(labels):
    for plan, label in labels.items():
        if "invoice" not in label["checks"]:
            continue
        for checks in label["checks"]["lines"].values():
            arithmetic = checks["line_arithmetic"]
            if "compared" in arithmetic:
                c = arithmetic["compared"]
                expected = half_up(dec(c["quantity"]["exact"]) * dec(c["unit_price"]["exact"]))
                assert dec(c["expected_line_amount"]["exact"]) == expected, plan
        total = label["checks"]["invoice"]["invoice_total_arithmetic"]
        if "compared" in total:
            c = total["compared"]
            computed = (
                sum(dec(a["exact"]) for a in c["line_amounts"])
                + dec(c["tax"]["exact"])
                + dec(c["shipping"]["exact"])
                - dec(c["discount"]["exact"])
            )
            assert dec(c["expected_total"]["exact"]) == computed, plan


def test_price_compared_values_match_cited_cells(labels):
    for label in labels.values():
        if "invoice" not in label["checks"]:
            continue
        for checks in label["checks"]["lines"].values():
            price = checks["unit_price_vs_po"]
            if "compared" in price:
                cited = [c for c in price["citations"] if "text_raw" in c]
                assert dec(cited[0]["text_raw"]) == dec(price["compared"]["invoice_unit_price"]["exact"])
                assert dec(cited[1]["text_raw"]) == dec(price["compared"]["po_unit_price"]["exact"])


def test_po_line_figures(files, batches):
    index = runtime_index(files)
    ordered = {
        (r["po_number"], r["po_line_number"]): r["ordered_quantity"]
        for (_, n), r in index.items()
        if "ordered_quantity" in r and n >= 2
    }
    checked = 0
    for b, data in batches.items():
        if "status" in data["po_lines"]:
            continue
        for ref, entry in data["po_lines"].items():
            confirmed = sum(dec(p["quantity"]) for p in entry["participants"] if p["demand_class"] == "confirmed")
            potential = sum(
                dec(p["quantity"])
                for p in entry["participants"]
                if p["demand_class"] in ("potential", "repeated_mapping")
            )
            received = sum(dec(r["received"]) for r in entry["contributing_receipts"])
            for check in ("receipt_coverage", "po_quantity_ceiling"):
                c = entry[check]["compared"]
                assert dec(c["confirmed_demand"]["exact"]) == confirmed, (b, ref)
                assert dec(c["potential_demand"]["exact"]) == potential, (b, ref)
            limit = entry["receipt_coverage"]["compared"]["limit"]
            if limit is not None:
                assert dec(limit["exact"]) == received, (b, ref)
            key = tuple(entry["po_line_key"].rsplit("/", 1))
            assert dec(entry["po_quantity_ceiling"]["compared"]["limit"]["exact"]) == dec(ordered[key]), (b, ref)
            if "metrics" in entry:
                shortfall = dec(entry["metrics"]["coverage_shortfall_quantity"]["exact"])
                assert shortfall == confirmed - received and potential == 0, (b, ref)
            checked += 1
    pending_tokens = {as_json(files, "evaluation/plan-map.json")["batches"][b]["token"] for b in ("DB4", "DB16")}
    po_line_rows = sum(
        len(parse_csv(d)) - 1
        for p, d in files.items()
        if p.endswith("purchase_orders.csv") and p.split("/")[1] not in pending_tokens
    )
    assert checked == po_line_rows == 57


def test_case_metrics(labels, batches):
    for plan, label in labels.items():
        for line, metrics in label.get("metrics", {}).items():
            line_fields = label["fields"]["lines"][line]
            q, p = dec(line_fields["quantity"]["value"]), dec(line_fields["unit_price"]["value"])
            assert dec(metrics["invoice_value"]["exact"]) == q * p, plan
            price = label["checks"]["lines"][line]["unit_price_vs_po"]
            if "price_variance" in metrics:
                po_price = dec(price["compared"]["po_unit_price"]["exact"])
                assert dec(metrics["price_variance"]["exact"]) == (p - po_price) * q, plan
            if "unsupported_quantity_value" in metrics:
                entries = [
                    e
                    for e in batches[label["identity"]["batch"]]["po_lines"].values()
                    if any(x["case"] == plan and x["line"] == line for x in e["participants"])
                ]
                assert len(entries) == 1 and len(entries[0]["participants"]) == 1
                c = entries[0]["receipt_coverage"]["compared"]
                excess = dec(c["confirmed_demand"]["exact"]) - dec(c["limit"]["exact"])
                assert dec(metrics["unsupported_quantity_value"]["exact"]) == excess * p, plan
    contract = {"DC03": ("4200", "200"), "DC10": ("6300", "300")}
    for plan, (value, variance) in contract.items():
        assert labels[plan]["metrics"]["1"]["invoice_value"]["display"] == f"{value}.00"
        assert labels[plan]["metrics"]["1"]["price_variance"]["display"] == f"{variance}.00"
    assert labels["DC05"]["metrics"]["1"]["unsupported_quantity_value"]["display"] == "600.00"
    assert labels["DC10"]["metrics"]["1"]["unsupported_quantity_value"]["display"] == "1050.00"


# ----- authored-label consistency (verification only; outcomes stay authored) -------------------------
def _participant_results(batches, plan):
    for data in batches.values():
        if "status" in data["po_lines"]:
            continue
        for entry in data["po_lines"].values():
            for participant in entry["participants"]:
                if participant["case"] == plan:
                    yield from (r["result"] for r in participant["case_results"].values())


def test_outcomes_consistent_with_authored_observations(labels, batches):
    for plan, label in labels.items():
        if "invoice" not in label["checks"]:
            continue
        results = [o["result"] for o in label["checks"]["invoice"].values()]
        results += [o["result"] for line in label["checks"]["lines"].values() for o in line.values()]
        results += list(_participant_results(batches, plan))
        open_findings = bool(label["issues"]) or any(r != "pass" for r in results)
        outcome = label["stage_outcome"]
        if outcome == "auto_cleared":
            assert not open_findings, plan
        else:
            assert outcome == "awaiting_review" and open_findings, plan
    assert labels["DC69"]["initial_outcome"] == "pending" and labels["DC69"]["stage_outcome"] == "awaiting_review"


# ----- batch reference findings ------------------------------------------------------------------------
@pytest.mark.parametrize(
    "batch,code,plan,po_ref,columns,raw",
    [
        ("DB14", "reference_key_conflict", "DC35", "P35/1", ["received_quantity"], ["30", "35"]),
        ("DB20", "reference_relationship_conflict", "DC63", "P63/1", ["supplier_id"], None),
    ],
)
def test_reference_findings_identify_affected_scope(files, labels, batches, batch, code, plan, po_ref, columns, raw):
    index = runtime_index(files)
    (finding,) = batches[batch]["reference_issues"]
    po_key = batches[batch]["po_lines"][po_ref]["po_line_key"]
    assert finding["code"] == code and finding["category"] == "input"
    assert finding["affected_cases"] == [plan]
    assert finding["affected_po_lines"] == [po_key]
    assert finding["blocked_checks"] == ["receipt_coverage"]
    assert finding["conflicting_columns"] == columns
    # Every cited cell resolves to the parsed runtime CSV.
    rows = []
    for cite in finding["citations"]:
        row = index[(cite["document_key"], cite["record_number"])]
        assert row[cite["column"]] == cite["text_raw"]
        rows.append(row)
    receipt_rows = [r for r in rows if "received_quantity" in r]
    assert receipt_rows and all(
        (r["receipt_id"], r["receipt_line_id"]) == (finding["receipt_id"], finding["receipt_line_id"])
        and f"{r['po_number']}/{r['po_line_number']}" == po_key
        for r in receipt_rows
    )
    if code == "reference_key_conflict":
        assert [r["received_quantity"] for r in receipt_rows] == raw
    else:
        (receipt_row,) = receipt_rows
        (po_row,) = [r for r in rows if "ordered_quantity" in r]
        assert receipt_row["supplier_id"] != po_row["supplier_id"]
        assert labels[plan]["fields"]["supplier_id"]["value"] == po_row["supplier_id"]
    # Dependent checks are blocked on the PO line and for every affected case.
    entry = batches[batch]["po_lines"][po_ref]
    assert entry["receipt_coverage"]["result"] == "unable_to_evaluate"
    assert entry["contributing_receipts"] == []
    assert {p["case"] for p in entry["participants"]} == {plan}
    assert all(p["case_results"]["receipt_coverage"]["result"] == "unable_to_evaluate" for p in entry["participants"])
    # Batch-scope findings are not case input issues.
    assert labels[plan]["issues"] == []


def test_no_other_batch_has_reference_findings(batches):
    assert {b for b, data in batches.items() if data["reference_issues"]} == {"DB14", "DB20"}


# ----- repeated PO-line mapping vs repeated source line number -------------------------------------------
def test_repeated_mapping_and_repeated_line_number_stay_distinct(labels, batches):
    mapping_po_lines = {"DC27": ("DB10", "P27/1"), "DC29": ("DB11", "P29/1"), "DC31": ("DB12", "P31/1")}
    for plan, (batch, po_ref) in mapping_po_lines.items():
        label = labels[plan]
        assert label["issues"] == [
            {"category": "unsupported", "code": "unsupported_repeated_po_line_mapping", "line": None}
        ], plan
        assert label["checks"]["invoice"]["record_structure"]["result"] == "pass", plan
        assert label["checks"]["invoice"]["invoice_total_arithmetic"]["result"] == "pass", plan
        assert sorted(label["checks"]["lines"]) == ["1", "2"], plan
        for checks in label["checks"]["lines"].values():
            assert checks["po_line_link"]["because"] == ["repeated_po_line_mapping"], plan
            assert checks["unit_price_vs_po"]["result"] == "unable_to_evaluate", plan
            assert checks["line_arithmetic"]["result"] == "pass", plan
            assert checks["unit_compatibility"]["result"] == "pass", plan
        for link in label["links"]["lines"].values():
            assert link["basis"] == "repeated_mapping" and link["expected"] is None
        referenced = {link["referenced"] for link in label["links"]["lines"].values()}
        entry = batches[batch]["po_lines"][po_ref]
        assert referenced == {entry["po_line_key"]}, plan
        mine = [p for p in entry["participants"] if p["case"] == plan]
        assert [(p["line"], p["demand_class"]) for p in mine] == [("1", "repeated_mapping"), ("2", "repeated_mapping")]

    dc61 = labels["DC61"]
    assert dc61["issues"] == [{"category": "input", "code": "repeated_line_number", "line": "1"}]
    record = dc61["checks"]["invoice"]["record_structure"]
    assert (record["result"], record["code"]) == ("fail", "repeated_line_number")
    assert dc61["checks"]["invoice"]["invoice_total_arithmetic"]["because"] == ["record_structure"]
    assert list(dc61["checks"]["lines"]) == ["1"]  # one line key; rows are not double-counted
    assert all(o["because"] == ["record_structure"] for o in dc61["checks"]["lines"]["1"].values())
    rows = [
        (ref, p["row_index"], p["demand_class"])
        for ref, entry in batches["DB20"]["po_lines"].items()
        for p in entry["participants"]
        if p["case"] == "DC61"
    ]
    assert rows == [("P61/1", 0, "unbounded"), ("P61/2", 1, "unbounded")]
    codes = {i["code"] for label in labels.values() if isinstance(label["issues"], list) for i in label["issues"]}
    assert {"unsupported_repeated_po_line_mapping", "repeated_line_number"} <= codes
    assert not [
        p
        for p, label in labels.items()
        if isinstance(label["issues"], list)
        and {"unsupported_repeated_po_line_mapping", "repeated_line_number"} <= {i["code"] for i in label["issues"]}
    ]


# ----- pending_render handoffs ----------------------------------------------------------------------------
PENDING_FORBIDDEN = {"result", "value", "execution_state", "text_raw", "record_number", "citations", "compared"}


def _pending_objects(value, path=()):
    if isinstance(value, dict):
        if value.get("status") == "pending_render":
            yield path, value
        for key, child in value.items():
            yield from _pending_objects(child, path + (key,))
    elif isinstance(value, list):
        for i, child in enumerate(value):
            yield from _pending_objects(child, path + (i,))


def test_pending_render_entries_are_handoffs_not_completed_claims(files, labels, batches):
    found = 0
    for name, doc in list(labels.items()) + [(b, data) for b, data in batches.items()]:
        for path, obj in _pending_objects(doc):
            found += 1
            assert obj["owner"] == "xSyncrAI-018", (name, path)
            assert not PENDING_FORBIDDEN & set(obj), (name, path)
            if "citations" in path:
                assert set(obj) == {"status", "owner", "target"} and obj["target"], (name, path)
    assert found > 0
    for plan, label in labels.items():
        status = label["provenance_status"]
        assert set(status) == set(label["identity"]["paths"]), plan
        for path, state in status.items():
            pending = state == {"status": "pending_render", "owner": "xSyncrAI-018"}
            assert pending == (path != "csv" or label["checks"].get("status") == "pending_render"), (plan, path)
        if label["checks"].get("status") == "pending_render":
            # No CSV evidence exists, so nothing downstream of extraction is labeled as completed.
            assert label["identity"]["paths"] == ["pdf_controlled"], plan
            for part in ("links", "issues"):
                assert label[part]["status"] == "pending_render", (plan, part)
            assert "metrics" not in label and "stage_po_lines" not in label, plan
            fields = dict(label["fields"])
            lines = fields.pop("lines")
            for field in list(fields.values()) + [f for line in lines.values() for f in line.values()]:
                assert field["provenance"] == {"status": "pending_render", "owner": "xSyncrAI-018"}, plan
            assert plan not in as_json(files, "evaluation/plan-map.json")["cases"], plan
        elif "csv" in label["identity"]["paths"]:
            assert status["csv"] == "complete_csv", plan
    pending_batches = {b for b, data in batches.items() if data["po_lines"].get("status") == "pending_render"}
    assert pending_batches == {"DB4", "DB16"}
    assert all(batches[b]["reference_issues"] == [] for b in pending_batches)
