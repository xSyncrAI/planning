import asyncio
import io
import json
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.contracts.reconciliation import ReconciliationRequest, Rejection
from src.reconciliation_worker import read_request
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.packs.procure_to_pay.rules import quantity_result
from src.workflows.reconciliation import ReconciliationRunner, validate_result
from tests.extraction.helpers import HEADER, LINE, uid
from tests.matching.helpers import PO, RECEIPT
from tests.reconciliation.helpers import batch, find, invoice


def run(req):
    return ReconciliationRunner()(req)


def test_clean():
    r = run(batch())
    assert all(c.result == "pass" for c in r.checks)
    assert not r.production_eligible and not r.attempts and not r.blockers


@pytest.mark.parametrize(
    "qty,price,amount,expected",
    [
        ("3", "33.3333", "100", "pass"),
        ("3", "33.3333", "99.99", "fail"),
        ("2.5", "0.05", "0.13", "pass"),
        ("0.001", "1", "0", "pass"),
        ("40.0001", "1", "40", "unable_to_evaluate"),
        ("3", "33.33335", "100", "unable_to_evaluate"),
        ("999999999999.999", "999999999999.9999", "0", "fail"),
    ],
)
def test_arithmetic(qty, price, amount, expected):
    r = run(
        batch(
            [
                invoice(
                    quantity=qty,
                    unit_price=price,
                    line_amount=amount,
                    invoice_total=amount,
                )
            ]
        )
    )
    assert find(r, "line_arithmetic")[0].result == expected
    if qty.startswith("999"):
        assert Decimal(
            find(r, "line_arithmetic")[0].compared["expected_line_amount"]
        ) == Decimal("999999999999998900000000")


def test_round_per_line_and_offset():
    rows = [
        {
            **HEADER,
            **LINE,
            "quantity": "2.5",
            "unit_price": "0.05",
            "line_amount": "0.13",
            "invoice_total": "0.26",
            "line_number": str(n),
        }
        for n in (1, 2)
    ]
    r = run(batch([rows]))
    assert all(c.result == "pass" for c in find(r, "line_arithmetic"))
    assert find(r, "invoice_total_arithmetic")[0].result == "pass"
    rows = [
        {
            **HEADER,
            **LINE,
            "quantity": q,
            "unit_price": p,
            "line_amount": a,
            "invoice_total": "250",
            "line_number": str(n),
        }
        for n, q, p, a in [(1, "10", "20", "210"), (2, "5", "10", "40")]
    ]
    r = run(batch([rows]))
    assert all(c.result == "fail" for c in find(r, "line_arithmetic"))
    assert find(r, "invoice_total_arithmetic")[0].result == "pass"


@pytest.mark.parametrize(
    "field,val,typ,wanted",
    [
        ("unit_price", "10.0001", "unit_price_vs_po", "fail"),
        ("tax", "", "invoice_total_arithmetic", "unable_to_evaluate"),
        ("unit", "BOX", "unit_compatibility", "fail"),
        ("currency", "EUR", "currency_supported", "fail"),
        ("po_number", "", "po_link", "unable_to_evaluate"),
        ("item_code", "OTHER", "po_line_link", "fail"),
    ],
)
def test_prerequisites(field, val, typ, wanted):
    r = run(batch([invoice(**{field: val})]))
    assert find(r, typ)[0].result == wanted
    if field != "unit_price":
        assert find(r, "line_arithmetic")[0].result == "pass"


def test_cumulative_and_ceiling():
    for received, coverage in [("50", "fail"), ("80", "pass")]:
        r = run(
            batch(
                [
                    invoice(quantity="40"),
                    invoice(quantity="40", invoice_number="INV-2"),
                ],
                pos=[{**PO, "ordered_quantity": "60"}],
                receipts=[{**RECEIPT, "received_quantity": received}],
            )
        )
        c = find(r, "receipt_coverage", "po_line")[0]
        assert c.result == coverage and len(c.participants) == 2
        assert c.compared["shortfall"] == ("30" if received == "50" else None)
        assert len(find(r, "receipt_coverage")) == 1
        assert find(r, "po_quantity_ceiling")[0].result == "fail"


@pytest.mark.parametrize(
    "limit,result", [("100", "pass"), ("50", "unable_to_evaluate"), ("35", "fail")]
)
def test_potential(limit, result):
    r = run(
        batch(
            [
                invoice(quantity="40"),
                invoice(quantity="30", po_line_number="", invoice_number="INV-2"),
            ],
            pos=[
                {**PO, "ordered_quantity": "200"},
                {**PO, "po_line_number": "2", "ordered_quantity": "200"},
            ],
            receipts=[
                {**RECEIPT, "received_quantity": limit},
                {
                    **RECEIPT,
                    "receipt_id": "RCV-2",
                    "po_line_number": "2",
                    "received_quantity": "100",
                },
            ],
        )
    )
    c = next(
        c
        for c in find(r, "receipt_coverage", "po_line")
        if c.compared["confirmed_demand"] == "40"
    )
    assert c.result == result


@pytest.mark.parametrize(
    "received,confirmed,wanted",
    [("60", "15", "pass"), ("50", "15", "unable_to_evaluate"), ("50", "55", "fail")],
)
def test_repeated_mapping(received, confirmed, wanted):
    rows = [{**HEADER, **LINE, "quantity": "20", "line_number": str(n)} for n in (1, 2)]
    r = run(
        batch(
            [rows, invoice(quantity=confirmed, invoice_number="INV-2")],
            pos=[{**PO, "ordered_quantity": "200"}],
            receipts=[{**RECEIPT, "received_quantity": received}],
        )
    )
    c = find(r, "receipt_coverage", "po_line")[0]
    assert c.result == wanted and c.compared["potential_demand"] == "40"
    assert all(
        c.result == "unable_to_evaluate" for c in find(r, "receipt_coverage", "line")
    )


def test_receipts_dedup_conflict_and_missing():
    r = run(batch(receipts=[RECEIPT, RECEIPT]))
    assert find(r, "receipt_coverage")[0].compared["limit"] == "10"
    r = run(batch(receipts=[RECEIPT, {**RECEIPT, "received_quantity": "20"}]))
    assert find(r, "receipt_coverage")[0].result == "unable_to_evaluate"
    assert find(r, "po_quantity_ceiling")[0].result == "pass"
    assert find(run(batch(receipts=[])), "receipt_coverage")[0].result == "fail"


def test_unknown_and_incomplete():
    for rows in ([invoice(quantity="")], [invoice(supplier_id="")]):
        assert (
            find(run(batch(rows)), "receipt_coverage")[0].result == "unable_to_evaluate"
        )
    r = run(batch(complete=False))
    assert find(r, "receipt_coverage")[0].result == "unable_to_evaluate"
    assert find(r, "duplicate_detection")[0].result == "unable_to_evaluate"
    assert find(r, "line_arithmetic")[0].result == "pass"
    assert (
        find(
            run(batch([invoice(po_number="", po_line_number="", item_code="OTHER")])),
            "receipt_coverage",
            "po_line",
        )[0].result
        == "pass"
    )


def rejection():
    return Rejection(
        disposition_id=uid("disposition"),
        actor_id=uid("actor"),
        authority_reference="local:review",
        recorded_at="2026-11-18T12:00:00Z",
        rationale="Synthetic rejected record",
    )


def test_rejected_duplicates_and_case_sensitivity():
    r = run(
        batch(
            [
                invoice(quantity="8"),
                invoice(quantity="8", invoice_total="99", po_number=""),
            ],
            rejections={1: rejection()},
        )
    )
    assert all(c.result == "fail" for c in find(r, "duplicate_detection"))
    assert find(r, "receipt_coverage", "po_line")[0].compared["confirmed_demand"] == "8"
    r = run(batch([invoice(), invoice(invoice_number="inv-1")]))
    assert all(c.result == "pass" for c in find(r, "duplicate_detection"))


@pytest.mark.parametrize("field", ["supplier_id", "invoice_number"])
def test_duplicate_uncertainty(field):
    r = run(batch([invoice(), invoice(**{field: ""})]))
    assert all(c.result == "unable_to_evaluate" for c in find(r, "duplicate_detection"))


@pytest.mark.parametrize("change", ["version", "duplicate", "identity", "labels"])
def test_closed_batch(change):
    d = batch().model_dump(mode="json")
    if change == "version":
        d["rule_version"] = "unknown"
    if change == "duplicate":
        d["entries"] *= 2
    if change == "identity":
        d["batch_id"] = uid("other")
    if change == "labels":
        d["expected"] = "pass"
    with pytest.raises(ValidationError):
        ReconciliationRequest.model_validate_json(json.dumps(d))


@pytest.mark.parametrize("field", ["links", "candidates", "fields", "references"])
def test_tampering(field):
    d = batch().model_dump(mode="json")
    e = d["entries"][0]
    if field == "fields":
        e["matching_request"]["extraction_result"]["fields"][0]["value"] = "altered"
    elif field == "links":
        e["matching_result"]["links"][0]["target_id"] = uid("invented")
    elif field == "candidates":
        e["matching_result"]["candidates"][0]["complete"] = False
    else:
        e["matching_result"]["references"][0]["values"]["supplier_name"] = "modified"
    with pytest.raises(ProcessingFailure):
        run(ReconciliationRequest.model_validate_json(json.dumps(d)))


def test_final_validation_and_deadline():
    r = run(batch())
    for update in (
        {"checks": r.checks[:-1]},
        {"provenance": r.provenance[:-1]},
        {"checks": (*r.checks, r.checks[0])},
    ):
        with pytest.raises(ValueError):
            validate_result(r.model_copy(update=update), r)
    b = Budget(clock=lambda: 0)
    b.deadline = 0
    with pytest.raises(ProcessingFailure):
        asyncio.run(ReconciliationRunner().run(batch(), budget=b))


def test_worker():
    proc = subprocess.run(
        [sys.executable, "-m", "src.reconciliation_worker"],
        input=batch().model_dump_json(),
        text=True,
        capture_output=True,
        cwd=Path(__file__).resolve().parents[2],
    )
    assert proc.returncode == 0 and not proc.stderr
    assert json.loads(proc.stdout)["production_eligible"] is False
    proc = subprocess.run(
        [sys.executable, "-m", "src.reconciliation_worker"],
        input="secret invalid",
        text=True,
        capture_output=True,
        cwd=Path(__file__).resolve().parents[2],
    )
    assert proc.returncode == 2 and not proc.stdout and "secret" not in proc.stderr
    data = batch().model_dump(mode="json")
    data["entries"][0]["matching_result"]["links"][0]["target_id"] = uid("forged")
    proc = subprocess.run(
        [sys.executable, "-m", "src.reconciliation_worker"],
        input=json.dumps(data),
        text=True,
        capture_output=True,
        cwd=Path(__file__).resolve().parents[2],
    )
    assert proc.returncode == 1 and not proc.stdout
    assert json.loads(proc.stderr)["error"]["code"] == "reconciliation_failed"
    with pytest.raises(ValueError):
        read_request(io.BytesIO(b"bad"))


def test_pure_precedence_boundaries():
    for q, wanted in [("50", "pass"), ("50.001", "fail")]:
        assert quantity_result(Decimal(50), Decimal(q), Decimal(0), False) == wanted
    assert (
        quantity_result(None, Decimal(100), Decimal(0), False) == "unable_to_evaluate"
    )
    assert quantity_result(Decimal(50), Decimal(60), Decimal(0), True) == "fail"


def test_conflicting_reference_and_same_invoice_membership():
    req = batch([invoice(), invoice(invoice_number="INV-2")])
    data = req.model_dump(mode="json")
    data["entries"][1]["matching_request"]["context"]["receipts"] = False
    with pytest.raises(ValidationError, match="conflicting_reference_snapshot"):
        ReconciliationRequest.model_validate_json(json.dumps(data))
    data = req.model_dump(mode="json")
    first = data["entries"][0]["matching_request"]["extraction_request"]
    second = data["entries"][1]["matching_request"]["extraction_request"]
    second["invoice_document_id"] = first["invoice_document_id"]
    second["documents"][0] = first["documents"][0]
    with pytest.raises(ValidationError, match="duplicate_registry_member"):
        ReconciliationRequest.model_validate_json(json.dumps(data))


def test_aggregate_bounds_and_transport(monkeypatch):
    req = batch()
    # Aggregate bounds count copies rather than hiding expansion behind deduplication.
    data = req.model_dump(mode="json")
    original = data["entries"][0]
    import copy

    data["entries"] = []
    for n in range(65):
        e = copy.deepcopy(original)
        identity = e["matching_request"]["extraction_request"]["identity"]
        identity["case_id"] = uid("bound-case-" + str(n))
        identity["request_id"] = uid("bound-request-" + str(n))
        for target in (
            e["matching_request"]["context"],
            e["matching_request"]["extraction_result"],
            e["matching_result"],
        ):
            target["identity"] = identity
        e["matching_request"]["extraction_request"]["invoice_group"] = str(n)
        data["entries"].append(e)
    with pytest.raises(ValidationError, match="aggregate_limit"):
        ReconciliationRequest.model_validate_json(json.dumps(data))
    import src.reconciliation_worker as worker

    monkeypatch.setattr(worker, "MAX_BYTES", 4)
    with pytest.raises(ValueError, match="input_too_large"):
        read_request(io.BytesIO(b"12345"))


def test_replay_bindings_and_corrections():
    data = batch().model_dump(mode="json")
    data["entries"][0]["matching_request"]["bindings"][0]["record_id"] = uid(
        "forged-record"
    )
    with pytest.raises(ProcessingFailure):
        run(ReconciliationRequest.model_validate_json(json.dumps(data)))
    data = batch().model_dump(mode="json")
    data["entries"][0]["matching_request"]["extraction_result"]["fields"][0][
        "original"
    ]["raw"] = "invented"
    with pytest.raises(ProcessingFailure):
        run(ReconciliationRequest.model_validate_json(json.dumps(data)))


def test_reference_currency_and_missing_amounts():
    r = run(batch(pos=[{**PO, "currency": "EUR"}]))
    assert find(r, "unit_price_vs_po")[0].result == "unable_to_evaluate"
    assert find(r, "receipt_coverage")[0].result == "pass"
    assert any("unsupported_currency" in c.codes for c in r.checks)
    for name in ("tax", "shipping", "discount"):
        assert (
            find(run(batch([invoice(**{name: ""})])), "invoice_total_arithmetic")[
                0
            ].result
            == "unable_to_evaluate"
        )


def test_maximum_input_amounts_do_not_clamp_derived_sum():
    maximum = "9999999999999999.99"
    rows = [
        {
            **HEADER,
            **LINE,
            "line_number": str(n),
            "line_amount": maximum,
            "tax": maximum,
            "shipping": maximum,
            "discount": "0",
            "invoice_total": maximum,
        }
        for n in (1, 2, 3)
    ]
    result = run(batch([rows]))
    check = find(result, "invoice_total_arithmetic")[0]
    assert check.result == "fail"
    assert check.compared["expected_total"] == "49999999999999999.95"
