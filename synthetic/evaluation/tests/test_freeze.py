"""Tests seal a disposable seed, never resolve or inspect the owner's cohort."""

import copy

import pytest

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.preparation import prepare, resume


def settings(configuration, sealed):
    return {**configuration, "dataset_version": sealed["record"]["sealed_version"]}


def test_freeze_and_exact_resume(sealed, tmp_path, configuration):
    raw = settings(configuration, sealed)
    root = tmp_path / "run"
    frozen = prepare(root, sealed["root"], raw, sealed["record"])
    assert resume(root, sealed["root"], raw, sealed["record"]) == frozen
    assert len([e for e in frozen["plan"]["executions"] if e["kind"] == "initial"]) == 36
    assert len(frozen["plan"]["actions"]) == 6
    assert all(e["unavailable_reason"] is None for e in frozen["plan"]["executions"])
    changed = {**raw, "timeout_seconds": 61}
    with pytest.raises(EvaluationError, match="frozen_configuration_changed"):
        resume(root, sealed["root"], changed, sealed["record"])
    with pytest.raises(EvaluationError, match="run_already_prepared"):
        prepare(root, sealed["root"], raw, sealed["record"])


def test_bad_commitment_prevents_any_run_write(sealed, tmp_path, configuration):
    bad = copy.deepcopy(sealed["record"])
    bad["commitment"] = "0" * 64
    root = tmp_path / "run"
    with pytest.raises(EvaluationError, match="seal_verification_failed"):
        prepare(root, sealed["root"], settings(configuration, sealed), bad)
    assert not root.exists()


def test_source_change_prevents_resume(sealed, tmp_path, configuration, monkeypatch):
    raw = settings(configuration, sealed)
    root = tmp_path / "run"
    prepare(root, sealed["root"], raw, sealed["record"])
    monkeypatch.setattr("synthetic.evaluation.preparation.source_identity", lambda: {"changed": True})
    with pytest.raises(EvaluationError, match="frozen_configuration_changed"):
        resume(root, sealed["root"], raw, sealed["record"])


def test_modified_disposable_input_stops_preparation(sealed, copy_of, tmp_path, configuration):
    cohort = copy_of()
    target = next((cohort / "runtime-inputs").rglob("*.csv"))
    target.chmod(0o600)
    target.write_bytes(target.read_bytes() + b"tamper")
    with pytest.raises(EvaluationError, match="seal_verification_failed"):
        prepare(tmp_path / "run", cohort, settings(configuration, sealed), sealed["record"])
    assert not (tmp_path / "run").exists()
