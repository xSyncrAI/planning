"""Cohort and freshness rules use persisted facts rather than carousel timers."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from src.batch_progress import summarize


def data(n=2):
    e = dict(
        total=n,
        pending=0,
        running=n,
        failed=0,
        completed=0,
        superseded=0,
        outcome_pending=0,
        accepted=0,
        historical=0,
        invalid=0,
        sync_available=True,
        reason_codes=[],
    )
    now = datetime.now(timezone.utc)
    rows = [
        dict(
            processing="running",
            disposition=None,
            payload=dict(
                stages=[
                    dict(
                        stage="extraction",
                        state="running",
                        unit="member_work",
                        total=2,
                        completed=1,
                        running=1,
                        failed=0,
                        queued=0,
                    )
                ]
            ),
            progress_revision=i + 1,
            last_progress_at=now,
            observed_at=now,
        )
        for i in range(n)
    ]
    files = dict(included=1, excluded=1, ready=1, pending=0, failed=0)
    return e, rows, files, now


def test_no_multiplication_of_unique_files_or_member_work():
    e, rows, files, now = data()
    p = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now)
    assert p.files.included == 1 and p.execution.total == 2
    assert p.stages[1].unit == "requests" and p.stages[1].running == 2
    assert p.active_stage == "extraction" and p.stages[0].state == "completed"


def test_fresh_observation_does_not_reset_actual_progress():
    e, rows, files, now = data()
    for r in rows:
        r["last_progress_at"] = now - timedelta(seconds=61)
    p = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now)
    assert p.observation == "stalled"
    assert p.observed_at == now and p.last_progress_at < now
    e["sync_available"] = False
    assert (
        summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now).observation
        == "unavailable"
    )


def test_workflow_completion_is_not_accepted_outcome():
    e, rows, files, now = data(1)
    e.update(running=0, completed=1, outcome_pending=1)
    rows[0].update(processing="completed", disposition="stored_unpromoted")
    p = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now)
    assert p.processing == "running" and p.stages[-1].state == "running"
    e.update(outcome_pending=0, accepted=1)
    rows[0]["disposition"] = "accepted"
    p = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now)
    assert p.processing == "completed" and p.active_stage == "outcomes"


def test_large_cohort_unknown_telemetry_and_partial_failure():
    e, rows, files, now = data(1000)
    rows[0].update(payload=None, processing="failed")
    e.update(running=999, failed=1)
    p = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now)
    assert p.execution.total == 1000 and p.stages[1].failed == 1
    rows[1]["payload"] = None
    p = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now)
    assert p.stages[1].total is None and p.observation == "unavailable"


def test_batch_focus_does_not_follow_one_request_ahead_of_queued_peers():
    e, rows, files, now = data(2)
    rows[0]["payload"]["stages"] = [
        dict(
            stage=name,
            state="completed",
            unit="member_work",
            total=1,
            completed=1,
            running=0,
            failed=0,
            queued=0,
        )
        for name in ("extraction", "matching", "reconciliation")
    ] + [
        dict(
            stage="outcomes",
            state="running",
            unit="member_work",
            total=1,
            completed=0,
            running=1,
            failed=0,
            queued=0,
        )
    ]
    rows[1].update(processing="pending", payload=None)
    e.update(pending=1, running=1)
    p = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now)
    assert p.active_stage == "extraction"
    rows[1].update(
        processing="running",
        payload=dict(
            stages=[
                dict(
                    stage="extraction",
                    state="running",
                    unit="member_work",
                    total=1,
                    completed=0,
                    running=1,
                    failed=0,
                    queued=0,
                )
            ]
        ),
    )
    e.update(pending=0, running=2)
    assert (
        summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now).active_stage
        == "extraction"
    )
    rows[1]["payload"]["stages"] = [
        dict(
            stage="extraction",
            state="completed",
            unit="member_work",
            total=1,
            completed=1,
            running=0,
            failed=0,
            queued=0,
        )
    ]
    assert (
        summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now).active_stage
        == "matching"
    )


def test_partial_or_absent_stage_observation_keeps_execution_totals():
    e, rows, files, now = data(2)
    for row in rows:
        row["payload"] = None
    for reason in (None, "workflow_timeout", "workflow_unavailable"):
        rows[0]["last_error"] = reason
        p = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now, version=2)
        assert p.execution.running == 2 and p.execution.total == 2
        assert p.observation == "unavailable" and p.stages[1].total is None


def test_blocked_v2_preserves_mixed_cohorts_and_v1_shape():
    e, rows, files, now = data(3)
    e.update(running=1, pending=1, failed=1)
    rows[0].update(
        processing="failed",
        payload={
            "stages": [
                dict(stage="extraction", state="failed"),
                dict(stage="matching", state="queued"),
            ]
        },
    )
    rows[1]["payload"] = {
        "stages": [
            dict(stage="extraction", state="completed"),
            dict(stage="matching", state="running"),
        ]
    }
    rows[2].update(processing="pending", payload=None)
    p = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now, version=2)
    matching = p.stages[2]
    assert (matching.running, matching.queued, matching.blocked, matching.failed) == (
        1,
        1,
        1,
        0,
    )
    assert (
        sum(
            [
                matching.running,
                matching.queued,
                matching.blocked,
                matching.failed,
                matching.completed,
            ]
        )
        == matching.total
    )
    v1 = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now)
    assert v1.progress_version == "batch-progress-v1"
    assert "blocked" not in v1.stages[2].model_dump()


def test_failure_retains_completed_prerequisites_and_blocks_later_stages():
    e, rows, files, now = data(1)
    e.update(running=0, failed=1)
    rows[0].update(
        processing="failed",
        payload={
            "stages": [
                dict(stage="extraction", state="completed"),
                dict(stage="matching", state="failed"),
            ]
        },
    )
    p = summarize(uuid4(), uuid4(), uuid4(), e, rows, files, now, version=2)
    assert [s.state for s in p.stages] == [
        "completed",
        "completed",
        "failed",
        "blocked",
        "blocked",
    ]
    assert p.stages[-1].blocked == 1 and p.processing == "failed"
