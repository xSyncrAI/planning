import pytest

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.scoring import (
    check_scores,
    exception_counts,
    field_correctness,
    iou,
    matching_correctness,
    paired_agreement,
    ratio,
    reliability,
    safety,
    traceability,
)


def test_exact_values_and_missing_classification():
    target = {
        "quantity": {"value": "2", "class": "present"},
        "invoice_number": {"value": "01", "class": "present"},
        "tax": {"value": None, "class": "unknown"},
    }
    actual = {"quantity": {"value": "2.00", "class": "present"}, "invoice_number": {"value": "1", "class": "present"}}
    assert field_correctness(target, actual)["metric"]["numerator"] == 1
    assert field_correctness(target, target)["metric"]["numerator"] == 3


def test_fixture_missing_sentinel_requires_explicit_missing_observation():
    target = {"supplier_id": {"value": "unknown", "class": "missing"}}
    actual = {"supplier_id": {"value": None, "class": "missing"}}
    assert field_correctness(target, actual)["metric"]["numerator"] == 1
    assert field_correctness(target, {})["metric"]["numerator"] == 0
    actual["supplier_id"]["class"] = "present"
    assert field_correctness(target, actual)["metric"]["numerator"] == 0
    target["supplier_id"]["class"] = "present"
    assert field_correctness(target, actual)["metric"]["numerator"] == 0


def test_matching_requires_exact_complete_candidates():
    target = {"supplier": {"expected": None, "name_candidates": ["a", "b"]}}
    for candidates in [["a"], ["a", "b", "c"], ["a", "b", "a"]]:
        assert matching_correctness(target, {"supplier": {"value": None, "name_candidates": candidates}})["metric"][
            "value"
        ].startswith("0")
    assert (
        matching_correctness(target, {"supplier": {"value": None, "name_candidates": ["b", "a"]}})["metric"][
            "numerator"
        ]
        == 1
    )


def test_precision_recall_and_issue_buckets():
    target = [dict(category="business", code="price_mismatch", line="1")]
    actual = [
        dict(category="business", code="price_mismatch", line="2"),
        dict(category="unsupported", code="unsupported_unit_conversion"),
    ]
    score = exception_counts(target, actual)
    assert (score["price"]["tp"], score["price"]["fp"], score["price"]["fn"]) == (0, 1, 1)
    assert score["quantity"]["recall"]["status"] == "undefined"
    with pytest.raises(EvaluationError, match="unknown_business_code"):
        exception_counts([], [dict(category="business", code="future")])


def test_shared_checks_once_and_conflicting_shared_observation():
    row = dict(
        scope="po_line",
        execution="run",
        path="csv",
        snapshot="snapshot",
        po_line_key="po/1",
        check_type="receipt_coverage",
        execution_state="completed",
        result="fail",
    )
    assert check_scores([row, row], [row])["expected_checks"] == 1
    with pytest.raises(EvaluationError, match="conflicting_shared_check"):
        check_scores([row], [row, {**row, "result": "pass"}])
    with pytest.raises(EvaluationError, match="unknown_check_type"):
        check_scores([{**row, "check_type": "future"}], [])


def test_safety_counts_and_failed_paths():
    score = safety({"a": "awaiting_review", "b": "auto_cleared"}, {"a": "auto_cleared", "b": None})
    assert score["unsafe_count"] == 1
    assert score["unsafe_auto_clear_rate"]["denominator"] == 1
    score = safety({"a": "awaiting_review"}, {"a": None})
    assert score["unsafe_auto_clear_rate"]["status"] == "undefined"
    assert score["unsafe_review_required_rate"]["value"] == "0.000000000000"


def test_source_support_and_localization_separate():
    targets = [dict(field_path="quantity", required=True, value="10", document_key="doc", page=1, bbox=[0, 0, 10, 10])]
    refs = {"quantity": [dict(document_key="doc", text="unrelated", page=1, bbox=[0, 0, 10, 10])]}
    score = traceability(targets, refs, lambda r: r)
    assert score["supported_linkage"]["numerator"] == 0
    assert score["localization_accuracy"]["numerator"] == 1
    refs["quantity"][0]["text"] = "10.0"
    score = traceability(targets, refs, lambda r: r)
    assert score["localization_accuracy"]["numerator"] == 1
    refs["quantity"][0].pop("bbox")
    score = traceability(targets, refs, lambda r: r)
    assert score["supported_linkage"]["numerator"] == 1
    assert score["localization_accuracy"]["reason"] == "no_provider_boxes"
    assert iou([0, 0, 10, 10], [0, 0, 5, 10]) == 0.5


def test_latency_retries_validity_isolation_and_pairing():
    rows = [
        dict(state=s, elapsed_ms=ms, retries=n, structured_valid=v, isolation_pass=i)
        for s, ms, n, v, i in [("completed", 10, 0, True, True), ("processing_failed", 30, 2, False, False)]
    ]
    score = reliability(rows)
    assert score["latency"] == dict(mean="20", p50="10", p95="30", sample_count=2)
    assert score["retries"] == 2
    assert score["failure_isolation"]["numerator"] == 1
    assert paired_agreement({"a": None, "b": "review"}, {"a": None, "b": "review"})["numerator"] == 1
    assert ratio(0, 0)["value"] is None
    with pytest.raises(EvaluationError):
        reliability([{**rows[0], "state": "pending"}])


def test_outcome_scoring_keeps_failed_and_stale_stage_observations():
    from synthetic.evaluation.scoring import outcome_correctness

    target = {"initial": "awaiting_review", "correction": "stale", "rerun": "auto_cleared"}
    actual = {"initial": None, "correction": "stale", "rerun": "human_resolved"}
    assert outcome_correctness(target, actual)["numerator"] == 1
    assert outcome_correctness(target, actual)["denominator"] == 3
    with pytest.raises(EvaluationError):
        outcome_correctness(target, {"initial": "awaiting_review"})


def test_missing_link_is_not_a_correct_explicit_null_link():
    target = dict(supplier=dict(expected=None))
    assert matching_correctness(target, dict(supplier={}))["metric"]["numerator"] == 0
    assert matching_correctness(target, dict(supplier=dict(value=None)))["metric"]["numerator"] == 1


def test_current_contract_business_and_input_vocabulary_is_explicit():
    rows = [
        dict(category="business", code="po_supplier_mismatch"),
        dict(category="business", code="po_line_item_mismatch"),
        dict(category="input", code="uncertain_value"),
    ]
    counts = exception_counts(rows, rows)
    assert counts["supplier"]["tp"] == 1 and counts["field_validation"]["tp"] == 1


def test_unmapped_line_is_wrong_without_removing_case_denominator():
    from synthetic.evaluation.assessment import score_initial

    label = dict(fields={}, links={"lines": {"1": dict(expected=None)}}, issues=[], initial_outcome="awaiting_review")
    observation = dict(
        stages={
            "extraction": dict(result=dict(fields=[])),
            "matching": dict(
                result=dict(
                    references=[], candidates=[], links=[dict(relation="po_line", source="unmapped", target_id=None)]
                )
            ),
        }
    )
    score = score_initial({}, observation, "completed", label, {}, {})
    assert score["metrics"]["matching_correctness"]["numerator"] == 0
    assert score["metrics"]["matching_correctness"]["denominator"] == 1
    assert score["private_details"]["links"]["reason"] == "unmapped_matching_line"


def test_runtime_structural_conflict_uses_the_fixture_class_vocabulary():
    from synthetic.evaluation.assessment import actual_fields

    extraction = dict(
        fields=[
            dict(
                field_path="records.row.invoice_number",
                value=None,
                status="structure_conflict",
                original=dict(references=[]),
            )
        ]
    )
    observed, _, _ = actual_fields(extraction)
    expected = dict(invoice_number={"value": None, "class": "conflict"})
    assert field_correctness(expected, observed)["metric"]["numerator"] == 1
