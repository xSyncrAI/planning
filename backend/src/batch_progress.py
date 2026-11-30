"""Authorized bounded projections. Progress never writes business state."""

# ruff: noqa: E501
from datetime import datetime, timezone

from sqlalchemy import text

from src import analysis_requests
from src.authorization import AccessDenied
from src.case_inspection import cursor, encode, identifier, query
from src.contracts.progress import (
    BatchProgress,
    BatchProgressV2,
    RunOutcomes,
    Stage,
    StageV2,
)

STAGES = ("readiness", "extraction", "matching", "reconciliation", "outcomes")


def summarize(org, batch, submission, execution, rows, files, now=None, *, version=1):
    now = now or datetime.now(timezone.utc)
    total = execution["total"]
    stages = [
        dict(
            stage="readiness",
            state="completed"
            if files["ready"] == files["included"]
            else "failed"
            if files["failed"]
            else "queued",
            unit="files",
            total=files["included"],
            completed=files["ready"],
            failed=files["failed"],
            pending=files["pending"],
            running=0,
        )
    ]
    stages[0]["queued"] = stages[0].pop("pending")
    if version == 2:
        stages[0]["blocked"] = 0
    for name in STAGES[1:]:
        counts = dict(completed=0, running=0, failed=0, queued=0)
        if version == 2:
            counts["blocked"] = 0
        unknown = 0
        for row in rows:
            values = (row.get("payload") or {}).get("stages", [])
            stage = next((v for v in values if v["stage"] == name), None)
            if name == "outcomes" and row.get("disposition") in {
                "accepted",
                "historical",
            }:
                state = "completed"
            elif stage and stage["state"] == "completed" and name != "outcomes":
                state = "completed"
            elif (
                row.get("processing") == "failed" or row.get("disposition") == "invalid"
            ):
                state = (
                    "failed"
                    if not stage or stage["state"] in {"running", "failed"}
                    else "blocked"
                )
            elif name == "outcomes" and row.get("processing") == "completed":
                state = "running"
            elif stage:
                state = stage["state"]
                # Workflow completion of outcome preparation still awaits application import.
                if name == "outcomes" and state == "completed":
                    state = "running"
            elif row.get("processing") == "pending" and not row.get("payload"):
                state = "queued"
            elif row.get("payload"):
                state = "queued"
            else:
                unknown += 1
                continue
            if version == 2 and (
                row.get("processing") == "failed" or row.get("disposition") == "invalid"
            ):
                # Keep already completed stages. The earliest unfinished prerequisite
                # owns the failure; later work cannot be honestly called queued.
                completed_stages = {
                    v["stage"] for v in values if v["state"] == "completed"
                }
                failed_stage = next(
                    (n for n in STAGES[1:] if n not in completed_stages), "outcomes"
                )
                if name not in completed_stages:
                    state = (
                        "failed"
                        if STAGES.index(name) <= STAGES.index(failed_stage)
                        else "blocked"
                    )
                elif name == "outcomes" and row.get("disposition") == "invalid":
                    state = "failed"
            counts[state if state in counts else "queued"] += 1
        status = (
            "unavailable"
            if unknown
            else "running"
            if counts["running"]
            else "queued"
            if counts["queued"]
            else "failed"
            if counts["failed"]
            else "blocked"
            if counts.get("blocked")
            else "completed"
        )
        stages.append(
            dict(
                stage=name,
                state=status,
                unit="requests",
                total=None if unknown else total,
                **counts,
            )
        )
    finished = (
        execution["pending"] == 0
        and execution["running"] == 0
        and execution["outcome_pending"] == 0
    )
    failures = execution["failed"] + execution["invalid"]
    processing = (
        (
            "failed"
            if failures == total
            else "partial_failure"
            if failures
            else "completed"
        )
        if finished
        else "running"
        if execution["running"] or execution["outcome_pending"]
        else "queued"
    )
    seen = [r["observed_at"] for r in rows if r.get("observed_at")]
    advanced = [r["last_progress_at"] for r in rows if r.get("last_progress_at")]
    last = max(advanced) if advanced else None
    observation = (
        "unavailable"
        if not execution["sync_available"]
        or any(
            r.get("last_error")
            in {
                "workflow_unavailable",
                "workflow_timeout",
                "observation_budget_exhausted",
            }
            for r in rows
        )
        or any(r.get("processing") == "running" and not r.get("payload") for r in rows)
        else "stalled"
        if not finished
        and processing == "running"
        and last
        and (now - last).total_seconds() > 60
        else "available"
    )
    # Focus the whole submission's earliest unfinished cohort. Prioritizing
    # running work alone jumps to one request's outcomes while peers are queued,
    # then back to extraction when those peers start.
    active = next(
        (
            s["stage"]
            for s in stages
            if s["state"] not in {"completed", "failed", "blocked"}
        ),
        "outcomes",
    )
    if finished:
        active = "outcomes"
    model, stage_model = (
        (BatchProgressV2, StageV2) if version == 2 else (BatchProgress, Stage)
    )
    return model(
        organization_id=org,
        batch_id=batch,
        submission_id=submission,
        revision=sum(r.get("progress_revision", 0) for r in rows),
        observed_at=max(seen) if seen else None,
        last_progress_at=last,
        observation=observation,
        processing=processing,
        active_stage=active,
        stages=[stage_model(**s) for s in stages],
        files=files,
        execution=execution,
    )


def progress(c, p, batch, submission, *, version=1):
    execution = analysis_requests.execution(c, p, batch, submission)
    rows = list(
        c.execute(
            text("""SELECT r.id AS request_id,coalesce(j.state,'pending') AS processing,j.disposition,j.observed_at,j.progress_revision,j.last_error,
        sp.payload,sp.last_progress_at FROM app.analysis_submission_requests m
        JOIN app.analysis_requests r ON r.organization_id=m.organization_id AND r.id=m.request_id
        LEFT JOIN app.sync_jobs j ON j.organization_id=r.organization_id AND j.request_id=r.id
        LEFT JOIN app.stage_projections sp ON sp.organization_id=r.organization_id AND sp.request_id=r.id
        WHERE m.organization_id=:org AND m.submission_id=:submission ORDER BY r.id LIMIT 1001"""),
            dict(org=p.organization_id, submission=submission),
        ).mappings()
    )
    if len(rows) > 1000 or len(rows) != execution["total"]:
        raise AccessDenied(503, "dependency_unavailable")
    files = dict(
        c.execute(
            text("""SELECT count(*) FILTER(WHERE f.disposition='included') AS included,
        count(*) FILTER(WHERE f.disposition<>'included') AS excluded,
        count(*) FILTER(WHERE f.disposition='included' AND v.state='succeeded' AND v.validated_hash=d.content_hash) AS ready,
        count(*) FILTER(WHERE f.disposition='included' AND v.state='failed') AS failed,
        count(*) FILTER(WHERE f.disposition='included' AND (v.state IS NULL OR v.state NOT IN ('succeeded','failed') OR v.state='succeeded' AND v.validated_hash IS DISTINCT FROM d.content_hash)) AS pending
        FROM app.batch_finalization_documents f JOIN app.documents d ON d.organization_id=f.organization_id AND d.id=f.document_id
        LEFT JOIN app.document_validations v ON v.organization_id=d.organization_id AND v.document_id=d.id
        WHERE f.organization_id=:org AND f.batch_id=:batch"""),
            dict(org=p.organization_id, batch=batch),
        )
        .mappings()
        .one()
    )
    rows = [dict(r, progress_revision=r["progress_revision"] or 0) for r in rows]
    return summarize(
        p.organization_id, batch, submission, execution, rows, files, version=version
    )


def discover(request, c, p):
    limit, q = query(request)
    limit = min(limit, 20)
    binding = [str(p.organization_id), "batch_progress"]
    after = cursor(q.get("cursor"), binding, [])
    args = dict(org=p.organization_id, limit=limit + 1)
    clause = ""
    if after:
        if len(after) != 1:
            raise AccessDenied(422, "invalid_case_query")
        args["after"] = identifier(after[0])
        clause = " AND s.id>:after"
    rows = list(
        c.execute(
            text(
                """SELECT s.id,s.batch_id FROM app.analysis_submissions s WHERE s.organization_id=:org AND s.case_id IS NULL
        AND EXISTS(SELECT 1 FROM app.analysis_submission_requests m LEFT JOIN app.sync_jobs j ON j.organization_id=m.organization_id AND j.request_id=m.request_id
        WHERE m.organization_id=s.organization_id AND m.submission_id=s.id AND (j.request_id IS NULL OR j.state IN ('pending','running') OR j.disposition='stored_unpromoted'))"""
                + clause
                + " ORDER BY s.id LIMIT :limit"
            ),
            args,
        ).mappings()
    )
    more = len(rows) > limit
    rows = rows[:limit]
    return dict(
        items=[progress(c, p, r["batch_id"], r["id"]) for r in rows],
        next_cursor=encode([1, binding, [], [str(rows[-1]["id"])]]) if more else None,
    )


def request_progress(request, c, p, batch, submission):
    page = analysis_requests.requests(request, c, p, batch, submission)
    items = []
    for row in page["items"]:
        payload = c.scalar(
            text(
                "SELECT payload FROM app.stage_projections WHERE organization_id=:org AND request_id=:id"
            ),
            dict(org=p.organization_id, id=row["id"]),
        )
        items.append(dict(request_id=row["id"], observation=payload))
    return dict(items=items, next_cursor=page["next_cursor"])


def outcomes(c, p, batch, submission):
    # Receipt authority binds both the batch and the selected submission before
    # any aggregate read. Never borrow the mutable cases' business outcome.
    analysis_requests.receipt(c, p, batch, submission)
    row = (
        c.execute(
            text("""
        SELECT count(*) AS total,
          count(*) FILTER (WHERE j.disposition='accepted') AS accepted,
          count(*) FILTER (WHERE j.disposition='accepted' AND ra.outcome='auto_cleared') AS auto_cleared,
          count(*) FILTER (WHERE j.disposition='accepted' AND ra.outcome='awaiting_review') AS review_required,
          count(*) FILTER (WHERE j.disposition='accepted' AND ra.outcome='human_resolved') AS human_resolved,
          count(*) FILTER (WHERE j.disposition='accepted' AND ra.request_id IS NULL) AS unavailable,
          count(*) FILTER (WHERE j.disposition='historical') AS historical,
          count(*) FILTER (WHERE j.disposition='invalid') AS invalid,
          count(*) FILTER (WHERE cs.active_request_id IS DISTINCT FROM r.id) AS superseded
        FROM app.analysis_submission_requests m
        JOIN app.analysis_requests r ON r.organization_id=m.organization_id AND r.id=m.request_id
        JOIN app.cases cs ON cs.organization_id=r.organization_id AND cs.id=r.case_id
        LEFT JOIN app.sync_jobs j ON j.organization_id=r.organization_id AND j.request_id=r.id
        LEFT JOIN app.analysis_results a ON a.organization_id=r.organization_id AND a.case_id=r.case_id AND a.request_id=r.id AND a.disposition='accepted'
        LEFT JOIN app.run_acceptances ra ON ra.organization_id=r.organization_id AND ra.case_id=r.case_id AND ra.request_id=r.id AND ra.result_id=a.id AND ra.complete
        WHERE m.organization_id=:org AND m.submission_id=:submission
    """),
            dict(org=p.organization_id, submission=submission),
        )
        .mappings()
        .one()
    )
    if row["total"] > 1000:
        raise AccessDenied(503, "dependency_unavailable")
    return RunOutcomes(
        organization_id=p.organization_id,
        batch_id=batch,
        submission_id=submission,
        observed_at=datetime.now(timezone.utc),
        **dict(row),
    )
