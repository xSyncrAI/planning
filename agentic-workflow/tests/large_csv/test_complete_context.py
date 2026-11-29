import pytest

from src.contracts.business_transport import canonical
from src.contracts.large_csv import BatchSnapshot, MatchingReceipt
from src.csv_reconcile_child import compute
from src.large_csv_store import plan
from src.workflows.csv_mapping import stage_evidence
from src.workflows.csv_stages import CsvStageSession
from tests.large_csv.fixtures import evidence, parent_snapshot


def receipts(parent, *, failed=None):
    _, source = stage_evidence(parent)
    session = CsvStageSession(source)
    _, _, tasks = plan(parent)
    result = []
    for task in tasks:
        observations = []
        for identity in task.case_ids:
            case = str(identity)
            observation = session.observe(case)
            observations.append(
                dict(
                    case_id=case,
                    state="failed" if case == failed else "completed",
                    request_json=None
                    if case == failed
                    else canonical(observation.request),
                    result_json=None if case == failed else canonical(observation),
                    error_code="provider_budget_exhausted" if case == failed else None,
                )
            )
        result.append(
            MatchingReceipt.model_validate_json(
                canonical(
                    dict(task=task.model_dump(mode="json"), observations=observations)
                )
            )
        )
    return result


def test_separate_child_receipts_retain_one_shared_thirty_unit_shortfall():
    value = parent_snapshot(evidence(count=2, shared=True)).model_dump(mode="json")
    value["configuration"]["matching"]["limits"]["registry_cases"] = 1
    for request in value["requests"]:
        request["configuration"] = value["configuration"]
    parent = BatchSnapshot.model_validate_json(canonical(value))
    inputs = receipts(parent)
    assert len(inputs) == 2 and all(len(r.observations) == 1 for r in inputs)
    result = compute(parent, inputs)
    shortages = [
        c for c in result.checks if c.scope == "po_line" and c.result == "fail"
    ]
    assert len(shortages) == 1
    assert shortages[0].compared["shortfall"] == "30"
    assert len(shortages[0].participants) == 2


def test_failed_sibling_receipt_cannot_produce_a_partial_global_result():
    parent = parent_snapshot(evidence(count=4))
    failed = str(parent.requests[-1].case_id)
    with pytest.raises(ValueError, match="csv_incomplete_observation"):
        compute(parent, receipts(parent, failed=failed))


def test_rejected_member_keeps_identity_but_is_excluded_from_shared_demand():
    from src.contracts.business_transport import fingerprint
    from tests.extraction.helpers import uid

    value = parent_snapshot(evidence(count=2, shared=True)).model_dump(mode="json")
    member = value["context"]["registry"][-1]
    recorded = "2026-11-29T12:00:00+00:00"
    member["rejected_at"] = recorded
    member["rejection"] = dict(
        disposition_id=uid("csv-rejection"),
        actor_id=uid("csv-owner"),
        authority_reference="decision:" + uid("csv-rejection"),
        authority_basis="owner review",
        recorded_at=recorded,
        rationale="Synthetic rejected duplicate upload",
    )
    for request in value["requests"]:
        request["case_input"] = next(
            m
            for m in value["context"]["registry"]
            if m["case_id"] == request["case_id"]
        )
        request["context_fingerprint"] = fingerprint(value["context"])
    parent = BatchSnapshot.model_validate_json(canonical(value))
    result = compute(parent, receipts(parent))
    quantity = [c for c in result.checks if c.scope == "po_line"]
    assert quantity and all(c.result == "pass" for c in quantity)
    assert all(len(c.participants) == 1 for c in quantity)
    assert set(result.case_ids) == {str(r.case_id) for r in parent.requests}
