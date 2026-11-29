import pytest

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.development import build
from synthetic.evaluation.preparation import prepare, resume


@pytest.mark.parametrize("dataset,cases", [("v0.1", 69), ("v0.2", 30)])
def test_development_versions_and_unavailable_steps(tmp_path, configuration, dataset, cases):
    cohort = tmp_path / "cohort"
    record = build(cohort, dataset)
    config = {**configuration, "dataset_version": record["sealed_version"]}
    frozen = prepare(tmp_path / "run", cohort, config, record)
    assert {c["control_key"] for c in frozen["plan"]["controls"]} == ({"FC01"} if dataset == "v0.1" else {"FC02"})
    assert len({e["case_key"] for e in frozen["plan"]["executions"]}) == cases
    if dataset == "v0.1":
        from synthetic.evaluation.controlled import profiles

        entries = [
            e
            for e in frozen["plan"]["executions"]
            if e["kind"] == "initial" and e["representation"] == "pdf_controlled"
        ]
        unchanged = next(e for e in frozen["plan"]["executions"] if e.get("step_id") == "AS07")
        assert unchanged["stage"] == "initial" and unchanged["suite"] == "business"
        supplied = profiles(cohort, entries)
        assert len(supplied) == 3
        assert all(set(p) == {"selector", "replacements"} for p in supplied)
        assert all(all(isinstance(v, str) for v in p["replacements"].values()) for p in supplied)
    blocked = {e["step"]["ID"] for e in frozen["plan"]["actions"] if e["unavailable_reason"]}
    assert blocked == ({"AS08", "AS09", "AS10", "AS11", "AS12", "AS13", "AS15", "AS16"} if dataset == "v0.1" else set())
    supplier = [e for e in frozen["plan"]["executions"] if e.get("step_id") == "AS09"]
    assert all(e["unavailable_reason"] == "supplier_confirmation_required" for e in supplier)
    deferred = [e for e in frozen["plan"]["executions"] if e["kind"] == "initial" and e["unavailable_reason"]]
    assert {e["case_key"] for e in deferred} == ({"DC69"} if dataset == "v0.1" else set())
    assert resume(tmp_path / "run", cohort, config, record) == frozen
    target = next((cohort / "runtime-inputs").rglob("*.csv"))
    target.write_bytes(b"tamper")
    with pytest.raises(EvaluationError, match="development_verification_failed"):
        resume(tmp_path / "run", cohort, config, record)
