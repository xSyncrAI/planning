from copy import deepcopy

import pytest

from src.decision_policy import basis_fingerprint, eligibility


def evidence():
    check = dict(
        id="check-1",
        check_type="unit_price_vs_po",
        scope="line",
        subject="case:line",
        compared={"actual": "12", "expected": "10"},
        participants=[dict(case_id="case", line_id="line", role="confirmed")],
        execution_state="completed",
        result="fail",
        issue_category="business",
        codes=["price_difference"],
        tolerance="0",
        provenance_ids=["derived-1"],
    )
    payload = dict(
        checks=[check],
        versions={"rule": "rules-v1"},
        blockers={"case": ["unit_price_vs_po:case:line"]},
        provenance=[
            dict(
                id="source-1",
                kind="source",
                citation={
                    "document_id": "document",
                    "source_record_id": "row",
                    "content_hash": "hash",
                    "text_raw": "12",
                },
                parents=[],
            ),
            dict(
                id="derived-1", kind="derived", value="actual=12", parents=["source-1"]
            ),
        ],
    )
    envelope = {"request": {"configuration": {"definition_fingerprint": "rule-hash"}}}
    return check, payload, envelope


def test_scope_ignores_run_and_node_ids_but_retains_evidence():
    c, p, e = evidence()
    original = basis_fingerprint(c, p, e)
    c["id"] = "next-check"
    c["provenance_ids"] = ["next-derived"]
    p["provenance"][0]["id"] = "next-source"
    p["provenance"][1].update(id="next-derived", parents=["next-source"])
    p["request_id"] = "next-run"
    assert basis_fingerprint(c, p, e) == original
    p["provenance"][0]["citation"]["content_hash"] = "changed"
    assert basis_fingerprint(c, p, e) != original


@pytest.mark.parametrize(
    "change", ["value", "rule", "authority", "candidate", "participant"]
)
def test_material_scope_changes(change):
    c, p, e = evidence()
    original = basis_fingerprint(c, p, e)
    if change == "value":
        c["compared"]["actual"] = "13"
    elif change == "rule":
        e["request"]["configuration"]["definition_fingerprint"] = "new-rule"
    elif change == "authority":
        p["provenance"][0]["authority_id"] = "new-correction"
    elif change == "candidate":
        c["compared"]["candidate_case_ids"] = "peer-2"
    else:
        c["participants"].append(
            dict(case_id="peer", line_id="peer-line", role="potential")
        )
    assert basis_fingerprint(c, p, e) != original


def test_unprovable_or_cyclic_lineage_fails_closed():
    c, p, e = evidence()
    p["provenance"][1]["parents"] = ["missing"]
    with pytest.raises(ValueError):
        basis_fingerprint(c, p, e)
    p["provenance"][1]["parents"] = ["derived-1"]
    with pytest.raises(ValueError):
        basis_fingerprint(c, p, e)


def test_partial_resolution_and_unknown_blockers():
    c, p, _ = evidence()
    q = deepcopy(c)
    q.update(id="quantity", check_type="receipt_coverage")
    p["checks"].append(q)
    p["blockers"]["case"].append("receipt_coverage:case:line")
    assert not eligibility(p, "case", [c["id"]])["can_close"]
    assert eligibility(p, "case", [c["id"], q["id"]])["can_close"]
    p["blockers"]["case"].append("missing_supplier")
    assert not eligibility(p, "case", [c["id"], q["id"]])["can_close"]


@pytest.mark.parametrize(
    "category,result,execution",
    [
        ("input", "fail", "completed"),
        ("unsupported", "fail", "completed"),
        ("processing", None, "processing_failed"),
        ("business", "unable_to_evaluate", "completed"),
    ],
)
def test_non_business_and_uncertainty_cannot_be_discharged(category, result, execution):
    c, p, _ = evidence()
    c.update(issue_category=category, result=result, execution_state=execution)
    assert not eligibility(p, "case", [c["id"]])["can_close"]
    assert eligibility(p, "case")["eligible"] == []


def test_all_checks_are_evaluated_without_mutation():
    c, p, _ = evidence()
    before = deepcopy(p)
    assert eligibility(p, "case", [c["id"]])["can_close"]
    assert before == p
    with pytest.raises(ValueError):
        eligibility(p, "foreign")
