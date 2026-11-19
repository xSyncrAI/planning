"""Adversarial final-output, metamorphic and independent comparator checks."""

import json
from decimal import Decimal

import pytest

from src.contracts.extraction import Correction
from src.contracts.reconciliation import ReconciliationRequest
from src.workflows.business_budget import ProcessingFailure
from src.workflows.extraction import ExtractionRunner
from src.workflows.matching import MatchingRunner
from src.workflows.reconciliation import ReconciliationRunner, validate_result
from tests.extraction.helpers import HEADER, LINE, uid
from tests.matching.helpers import PO, RECEIPT
from tests.reconciliation.fixtures import compare_observation
from tests.reconciliation.helpers import batch, find, invoice
from tests.reconciliation.test_rules import rejection


def test_final_lineage_and_calculations():
    result = ReconciliationRunner()(batch())
    check = result.checks[0]
    for mutated in (
        check.model_copy(update={"participants": ()}),
        check.model_copy(update={"compared": {"invented": "99"}}),
        check.model_copy(update={"references": ("invented",)}),
    ):
        with pytest.raises(ValueError):
            validate_result(
                result.model_copy(update={"checks": (mutated, *result.checks[1:])}),
                result,
            )
    node = result.provenance[0]
    cyclic = node.model_copy(update={"parents": (node.id,)})
    bad = result.model_copy(update={"provenance": (cyclic, *result.provenance[1:])})
    # Even an expected graph cannot bless cyclic lineage.
    with pytest.raises(ValueError, match="invalid_lineage"):
        validate_result(bad, bad)


def test_valid_correction_preserves_original():
    req = batch([invoice(quantity="40.0001")])
    entry = req.entries[0]
    matching = entry.matching_request
    field = next(
        f
        for f in matching.extraction_result.fields
        if f.field_path.endswith(".quantity")
    )
    identity = matching.context.identity
    correction = Correction(
        correction_id=uid("correction"),
        organization_id=identity.organization_id,
        case_id=identity.case_id,
        input_revision=identity.input_revision,
        field_path=field.field_path,
        replacement_raw="2",
        actor_id=uid("actor"),
        authority_reference="local:review",
        recorded_at="2026-11-18T00:00:00Z",
    )
    extraction_request = matching.extraction_request.model_copy(
        update={"corrections": (correction,)}
    )
    extraction_result = ExtractionRunner()(extraction_request)
    matching = matching.model_copy(
        update={
            "extraction_request": extraction_request,
            "extraction_result": extraction_result,
        }
    )
    entry = entry.model_copy(
        update={
            "matching_request": matching,
            "matching_result": MatchingRunner()(matching),
        }
    )
    req = req.model_copy(update={"entries": (entry,)})
    result = ReconciliationRunner()(req)
    assert find(result, "line_arithmetic")[0].result == "pass"
    assert any(
        n.kind == "correction" and n.authority_id == correction.correction_id
        for n in result.provenance
    )
    original = next(
        f
        for f in result.registry[0].extraction.fields
        if f.field_path == field.field_path
    )
    assert original.original.raw == "40.0001" and original.original_findings
    data = req.model_dump(mode="json")
    data["entries"][0]["matching_request"]["extraction_request"]["corrections"][0][
        "input_revision"
    ] = "2"
    with pytest.raises(ValueError):
        ReconciliationRequest.model_validate_json(json.dumps(data))


def summary(result):
    return sorted(
        (c.check_type, c.scope, c.result, tuple(sorted(c.compared.items())))
        for c in result.checks
    )


def test_metamorphic_order_repeats_and_rejection():
    rows = [
        {**HEADER, **LINE, "line_number": str(n), "po_line_number": str(n)}
        for n in (1, 2)
    ]
    pos = [PO, {**PO, "po_line_number": "2"}]
    receipts = [RECEIPT, {**RECEIPT, "receipt_id": "RCV-2", "po_line_number": "2"}]
    a = batch([rows], pos=pos, receipts=receipts)
    b = batch(
        [list(reversed(rows))],
        pos=list(reversed(pos)),
        receipts=list(reversed(receipts)),
    )
    assert summary(ReconciliationRunner()(a)) == summary(ReconciliationRunner()(b))
    c = batch([rows], pos=pos, receipts=[*receipts, *receipts])
    assert summary(ReconciliationRunner()(a)) == summary(ReconciliationRunner()(c))
    a = batch([invoice(quantity="8"), invoice(quantity="8")])
    b = batch(
        [invoice(quantity="8"), invoice(quantity="8")], rejections={1: rejection()}
    )
    ar, br = ReconciliationRunner()(a), ReconciliationRunner()(b)
    assert find(ar, "receipt_coverage")[0].result == "fail"
    assert find(br, "receipt_coverage")[0].result == "pass"
    assert all(
        c.result == "fail"
        for c in find(ar, "duplicate_detection") + find(br, "duplicate_detection")
    )


def test_comparator_rejects_planted_result_and_metric():
    check = find(ReconciliationRunner()(batch()), "line_arithmetic")[0]
    expected = {"result": "pass", "compared": {"expected_line_amount": {"exact": "20"}}}
    compare_observation(check, expected)
    with pytest.raises(AssertionError):
        compare_observation(check, {**expected, "result": "fail"})
    with pytest.raises(AssertionError):
        compare_observation(
            check,
            {"result": "pass", "compared": {"expected_line_amount": {"exact": "21"}}},
        )


def test_no_combined_exposure_and_precision_independent():
    from decimal import localcontext

    req = batch(
        [
            invoice(
                quantity="60",
                unit_price="105",
                line_amount="6300",
                invoice_total="6300",
            )
        ],
        pos=[{**PO, "unit_price": "100", "ordered_quantity": "100"}],
        receipts=[{**RECEIPT, "received_quantity": "50"}],
    )
    with localcontext() as ctx:
        ctx.prec = 9
        result = ReconciliationRunner()(req)
    assert find(result, "unit_price_vs_po")[0].compared["price_variance"] == "300"
    assert find(result, "receipt_coverage")[0].compared["shortfall"] == "10"
    assert all("combined_exposure" not in c.compared for c in result.checks)
    assert (
        Decimal(find(result, "line_arithmetic")[0].compared["expected_line_amount"])
        == 6300
    )


def test_output_overflow(monkeypatch):
    import src.workflows.reconciliation as module

    req = batch()
    # Output validation remains bounded for inflated observations.
    runner = ReconciliationRunner()
    original = module.MAX_BYTES
    monkeypatch.setattr(module, "MAX_BYTES", len(req.model_dump_json().encode()) + 10)
    assert module.MAX_BYTES < original
    # Our verbose evidence-backed output is larger than this request-local cap.
    with pytest.raises(ProcessingFailure):
        runner(req)
    monkeypatch.setattr(module, "MAX_BYTES", original)

    # The actual isolated parser cleanup is covered by the Linux probe and 046 tests.


def test_confirmed_demand_survives_incomplete_unrelated_reference_context():
    req = batch([invoice(quantity="20")])
    entry = req.entries[0]
    matching = entry.matching_request
    matching = matching.model_copy(
        update={
            "context": matching.context.model_copy(update={"purchase_orders": False})
        }
    )
    matched = MatchingRunner()(matching)
    assert matched.links[-1].confirmed and not matched.candidates[0].complete
    req = req.model_copy(
        update={
            "entries": (
                entry.model_copy(
                    update={"matching_request": matching, "matching_result": matched}
                ),
            )
        }
    )
    result = ReconciliationRunner()(req)
    for typ in ("receipt_coverage", "po_quantity_ceiling"):
        check = find(result, typ, "po_line")[0]
        assert check.compared["confirmed_demand"] == "20" and check.result == "fail"
