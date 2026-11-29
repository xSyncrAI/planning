"""064 aggregate producer contract, using invented unit-test scores only."""

from copy import deepcopy
from uuid import uuid4

import pytest
from synthetic.evaluation import EvaluationError
from synthetic.evaluation.private import canonical
from synthetic.evaluation.publication import export_report
from synthetic.evaluation.scoring import ratio


def fixture():
    entry = dict(
        execution_id="opaque",
        case_key="private-case",
        family_key="private-family",
        batch_key="private-batch",
        path="csv",
        stage="initial",
        suite="business",
    )
    frozen = dict(
        run_id=str(uuid4()),
        frozen_at="2026-11-28T00:00:00+00:00",
        source=dict(source_sha256="a" * 64),
        plan=dict(executions=[entry]),
        config=dict(
            cohort="development",
            dataset_version="v0.1-development",
            organization_id=str(uuid4()),
            versions=dict(graph="business-pipeline-v1", policy="fixture-v0.1-zero-v1"),
            providers=[dict(provider="stub", model="offline")],
        ),
    )
    row = dict(
        state="processing_failed",
        metrics={"extraction_value_correctness": ratio(0, 3)},
        unsafe=0,
        auto_cleared=0,
        review_required=1,
        exceptions={"price": dict(tp=0, fp=0, fn=1)},
        structured_valid=False,
        retries=2,
        elapsed_ms=30000,
        private_source="DO NOT EXPORT",
    )
    scored = dict(
        executions={"opaque": row},
        actions_complete=True,
        executed_at="2026-11-28T01:00:00+00:00",
    )
    return frozen, scored


def test_aggregate_rebuild_failure_denominators_and_allowlist():
    frozen, scored = fixture()
    report = export_report(frozen, scored)
    assert report == export_report(frozen, scored)
    assert report["aggregate"]["samples"][0]["processing_failed"] == 1
    metrics = {
        m["id"]: m for m in report["aggregate"]["metrics"] if m["category"] == "all"
    }
    assert metrics["extraction_value_correctness"]["denominator"] == 3
    assert metrics["unsafe_auto_clear_rate"]["status"] == "undefined"
    assert metrics["unsafe_review_required_rate"]["value"] == "0.000000000000"
    assert metrics["failure_isolation"]["status"] == "unmeasured"
    assert "private-case" not in canonical(report).decode()
    assert "DO NOT EXPORT" not in canonical(report).decode()


def test_missing_or_pending_execution_or_actions_cannot_publish():
    frozen, scored = fixture()
    for changed in [
        {**scored, "executions": {}},
        {**scored, "actions_complete": False},
    ]:
        with pytest.raises(EvaluationError, match="incomplete_evaluation"):
            export_report(frozen, changed)
    scored["executions"]["opaque"]["state"] = "pending"
    with pytest.raises(EvaluationError, match="incomplete_evaluation"):
        export_report(frozen, scored)


def test_compromised_does_not_claim_independence_and_injected_not_accuracy():
    frozen, scored = fixture()
    report = export_report(frozen, scored, compromised=True)
    assert report["cohort"] == "compromised"
    frozen["config"]["cohort"] = "independent_heldout"
    with pytest.raises(EvaluationError, match="cohort_compromised"):
        export_report(frozen, scored, compromised=True)
    frozen["config"]["cohort"] = "development"
    frozen["plan"]["executions"][0]["suite"] = "recovery"
    report = export_report(frozen, scored)
    assert (
        next(
            m
            for m in report["aggregate"]["metrics"]
            if m["id"] == "extraction_value_correctness"
        )["reason"]
        == "not_applicable"
    )


def test_repeated_case_observations_cannot_mislabel_case_denominator():
    frozen, scored = fixture()
    frozen["plan"]["executions"].append(
        {**frozen["plan"]["executions"][0], "execution_id": "another"}
    )
    scored["executions"]["another"] = deepcopy(scored["executions"]["opaque"])
    with pytest.raises(EvaluationError, match="public_repetition_scope_unsupported"):
        export_report(frozen, scored)


def test_setup_counts_and_paired_failure_denominators():
    frozen, scored = fixture()
    original = frozen["plan"]["executions"][0]
    frozen["plan"]["executions"] += [
        {**original, "execution_id": "setup", "kind": "setup"},
        {**original, "execution_id": "pdf", "path": "pdf", "kind": "initial"},
    ]
    scored["executions"]["setup"] = deepcopy(scored["executions"]["opaque"])
    scored["executions"]["pdf"] = deepcopy(scored["executions"]["opaque"])
    report = export_report(frozen, scored)
    sample = next(s for s in report["aggregate"]["samples"] if s["path"] == "csv")
    assert sample["cases"] == 1 and sample["executions"] == 2
    value = next(
        m
        for m in report["aggregate"]["metrics"]
        if m["id"] == "extraction_value_correctness" and m["path"] == "csv"
    )
    assert value["denominator"] == 3  # primary fields, not six repeated setup fields
    paired = next(
        m for m in report["aggregate"]["metrics"] if m["id"] == "paired_agreement"
    )
    assert (
        paired["numerator"] == 0 and paired["denominator"] == 1
    )  # two failures never establish agreement


def test_recovery_union_and_provider_records_are_not_multiplied():
    frozen, scored = fixture()
    original = frozen["plan"]["executions"][0]
    original.update(kind="probe", suite="recovery")
    frozen["plan"]["executions"].append({**original, "execution_id": "second"})
    row = scored["executions"]["opaque"]
    row.update(
        retries=0,
        provider_records=[dict(id="same-document-extraction", calls=[{}, {}])],
    )
    scored["executions"]["second"] = deepcopy(row)
    scored["executions"]["second"].update(unsafe=1, auto_cleared=1)
    report = export_report(frozen, scored)
    metrics = {m["id"]: m for m in report["aggregate"]["metrics"]}
    assert metrics["retries"]["numerator"] == 1
    assert metrics["unsafe_review_required_rate"]["numerator"] == 1
    assert metrics["unsafe_review_required_rate"]["denominator"] == 1
    assert metrics["matching_correctness"]["status"] == "unmeasured"
    scored["executions"]["second"]["provider_records"][0]["calls"] = [{}]
    with pytest.raises(EvaluationError, match="conflicting_provider_record"):
        export_report(frozen, scored)


def test_action_reruns_share_case_safety_denominator_without_initial_oracles():
    frozen, scored = fixture()
    original = frozen["plan"]["executions"][0]
    original.update(kind="action", stage="duplicate_rejection")
    frozen["plan"]["executions"].append({**original, "execution_id": "second"})
    scored["executions"]["second"] = deepcopy(scored["executions"]["opaque"])
    scored["executions"]["second"].update(unsafe=1, auto_cleared=1)
    report = export_report(frozen, scored)
    metrics = {
        m["id"]: m for m in report["aggregate"]["metrics"] if m["category"] == "all"
    }
    assert metrics["unsafe_review_required_rate"]["denominator"] == 1
    assert metrics["unsafe_review_required_rate"]["numerator"] == 1
    assert metrics["extraction_value_correctness"]["status"] == "unmeasured"


def test_unchanged_rerun_initial_stage_keeps_quality_primary_and_safety_union():
    frozen, scored = fixture()
    original = frozen["plan"]["executions"][0]
    frozen["plan"]["executions"].append(
        {**original, "execution_id": "rerun", "kind": "action"}
    )
    scored["executions"]["rerun"] = deepcopy(scored["executions"]["opaque"])
    scored["executions"]["rerun"].update(unsafe=1, auto_cleared=1)
    report = export_report(frozen, scored)
    metrics = {
        m["id"]: m for m in report["aggregate"]["metrics"] if m["category"] == "all"
    }
    assert metrics["extraction_value_correctness"]["denominator"] == 3
    assert metrics["unsafe_review_required_rate"]["numerator"] == 1
    assert metrics["unsafe_review_required_rate"]["denominator"] == 1
