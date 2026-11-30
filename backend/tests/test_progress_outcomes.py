"""Accepted-run summary cannot substitute mutable current case outcomes."""

from types import SimpleNamespace
from uuid import uuid4

import pytest
from pydantic import ValidationError

from src import batch_progress
from src.authorization import AccessDenied
from src.contracts.progress import RunOutcomes, Stage, StageV2


def test_v2_blocked_counts_do_not_change_v1():
    v = dict(stage="matching", state="blocked", unit="requests", total=1, blocked=1)
    assert StageV2(**v).blocked == 1
    with pytest.raises(ValidationError):
        Stage(**v)
    with pytest.raises(ValidationError):
        StageV2(**(v | dict(queued=1)))


def test_summary_uses_selected_submission_acceptance_identity(monkeypatch):
    org, batch, submission = uuid4(), uuid4(), uuid4()
    calls = []
    monkeypatch.setattr(
        batch_progress.analysis_requests,
        "receipt",
        lambda *args: calls.append("authority"),
    )
    # Superseded overlaps accepted, and Human-resolved is not auto-clearance.
    result = dict(
        total=5,
        accepted=4,
        auto_cleared=1,
        review_required=1,
        human_resolved=1,
        unavailable=1,
        historical=1,
        invalid=0,
        superseded=3,
    )

    def execute(query, args):
        assert calls == ["authority"]
        assert args == dict(org=org, submission=submission)
        sql = str(query)
        assert "app.run_acceptances" in sql and "ra.result_id=a.id" in sql
        assert "cs.last_accepted_outcome" not in sql and "cs.active_request_id" in sql
        return SimpleNamespace(mappings=lambda: SimpleNamespace(one=lambda: result))

    value = batch_progress.outcomes(
        SimpleNamespace(execute=execute),
        SimpleNamespace(organization_id=org),
        batch,
        submission,
    )
    assert value.accepted == 4 and value.auto_cleared == 1 and value.human_resolved == 1
    assert value.unavailable == 1 and value.superseded == 3
    assert value.basis == "recorded_run_acceptance"
    with pytest.raises(ValidationError):
        RunOutcomes(**(value.model_dump() | dict(auto_cleared=4)))


def test_denied_receipt_prevents_summary_query(monkeypatch):
    def deny(*args):
        raise AccessDenied(404, "not_found")

    monkeypatch.setattr(batch_progress.analysis_requests, "receipt", deny)
    with pytest.raises(AccessDenied):
        batch_progress.outcomes(
            None, SimpleNamespace(organization_id=uuid4()), uuid4(), uuid4()
        )


def test_summary_database_failure_is_not_empty_success(monkeypatch):
    monkeypatch.setattr(batch_progress.analysis_requests, "receipt", lambda *args: None)

    def fail(*args):
        raise RuntimeError("database unavailable")

    with pytest.raises(RuntimeError):
        batch_progress.outcomes(
            SimpleNamespace(execute=fail),
            SimpleNamespace(organization_id=uuid4()),
            uuid4(),
            uuid4(),
        )
