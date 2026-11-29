"""Scoped metadata and transactional publication; no workflow calls."""

# SQL clauses are kept intact for review.
# ruff: noqa: E501

import json

from sqlalchemy import text

from src.analysis_capacity import apply_readiness, limits
from src.authorization import AccessDenied
from src.case_corrections import owner
from src.case_inspection import cursor, encode, identifier, query


def checked(value):
    if "error" in value:
        code = value["error"]
        status = (
            404
            if code == "not_found"
            else 503
            if code == "dependency_unavailable"
            else 409
        )
        raise AccessDenied(status, code)
    return value


def locate(c, p, batch, case=None):
    if case is not None:
        row = (
            c.execute(
                text(
                    "SELECT batch_id,version FROM app.cases WHERE organization_id=:org AND id=:case"
                ),
                dict(org=p.organization_id, case=case),
            )
            .mappings()
            .first()
        )
        if not row:
            raise AccessDenied(404, "not_found")
        return row["batch_id"], str(row["version"])
    exists = c.scalar(
        text("SELECT id FROM app.batches WHERE organization_id=:org AND id=:batch"),
        dict(org=p.organization_id, batch=batch),
    )
    if not exists:
        raise AccessDenied(404, "not_found")
    return batch, None


def has_pdf(c, p, batch):
    return c.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM app.batch_finalization_documents f JOIN app.document_validations v ON v.organization_id=f.organization_id AND v.document_id=f.document_id WHERE f.organization_id=:org AND f.batch_id=:batch AND f.disposition='included' AND v.detected_profile='pdf')"
        ),
        dict(org=p.organization_id, batch=batch),
    )


def csv_layout(c, p, batch):
    return c.scalar(
        text(
            "SELECT count(*)=4 AND coalesce(bool_and(v.detected_profile IS NOT DISTINCT FROM 'csv'),false) FROM app.batch_finalization_documents f LEFT JOIN app.document_validations v ON v.organization_id=f.organization_id AND v.document_id=f.document_id WHERE f.organization_id=:org AND f.batch_id=:batch AND f.disposition='included'"
        ),
        dict(org=p.organization_id, batch=batch),
    )


def csv_lane(c, p, batch):
    return c.scalar(
        text("SELECT app.csv_batch_lane(:org,:batch)"),
        dict(org=p.organization_id, batch=batch),
    )


def readiness(c, p, batch, case=None, settings=None):
    batch, version = locate(c, p, batch, case)
    config = getattr(settings, "extraction_configuration", None)
    pdf = config is not None and has_pdf(c, p, batch)
    lane = csv_lane(c, p, batch) if settings is not None and not pdf else None
    enabled = getattr(settings, "large_csv_enabled", False)
    csv = enabled and lane != "legacy" and csv_layout(c, p, batch)
    value = checked(
        c.scalar(
            text(
                "SELECT app.pdf_analysis_readiness(:org,:batch,CAST(:extraction AS jsonb))"
                if pdf
                else "SELECT app.csv_analysis_readiness(:org,:batch,CAST(:caps AS jsonb))"
                if csv
                else "SELECT app.analysis_readiness(:org,:batch)"
            ),
            dict(
                org=p.organization_id,
                batch=batch,
                **({"extraction": config.model_dump_json()} if pdf else {}),
                **({"caps": json.dumps(limits(settings, csv=csv))} if csv else {}),
            ),
        )
    )
    if settings is not None:
        value = apply_readiness(value, limits(settings, pdf=pdf, csv=csv))
    if lane == "csv" and not enabled:
        value["allowed"] = False
        value["reason_codes"].append("csv_worker_unavailable")
    value["expected_case_version"] = version
    value["blockers_url"] = (
        f"/api/v1/organizations/{p.organization_id}/batches/{batch}"
        if value["reason_codes"]
        else None
    )
    if case:
        value["allowed"] = value["owner_eligible"] and not value["reason_codes"]
        if (
            c.scalar(
                text(
                    "SELECT rejected_at FROM app.cases WHERE organization_id=:org AND id=:case"
                ),
                dict(org=p.organization_id, case=case),
            )
            is not None
        ):
            value["allowed"] = False
            value["reason_codes"].append("case_not_editable")
    return value


def submit(c, p, batch, case, key, command, settings):
    owner(p)
    batch, _ = locate(c, p, batch, case)
    if bool(case) != (command.expected_case_version is not None):
        raise AccessDenied(422, "validation_error")
    pdf = settings.extraction_configuration is not None and has_pdf(c, p, batch)
    csv = (
        not pdf
        and getattr(settings, "large_csv_enabled", False)
        and csv_lane(c, p, batch) != "legacy"
        and csv_layout(c, p, batch)
    )
    caps = limits(settings, pdf=pdf, csv=csv)
    c.exec_driver_sql("SET LOCAL lock_timeout='5s'")
    c.exec_driver_sql("SET LOCAL statement_timeout='10s'")
    return checked(
        c.scalar(
            text(
                "SELECT app.submit_owner_pdf_analysis(:org,:batch,:case,:key,CAST(:cmd AS jsonb),CAST(:caps AS jsonb))"
                if pdf
                else "SELECT app.submit_owner_csv_analysis(:org,:batch,:case,:key,CAST(:cmd AS jsonb),CAST(:caps AS jsonb))"
                if csv
                else "SELECT app.submit_owner_analysis(:org,:batch,:case,:key,CAST(:cmd AS jsonb),CAST(:caps AS jsonb))"
            ),
            dict(
                org=p.organization_id,
                batch=batch,
                case=case,
                key=key,
                cmd=command.model_dump_json(exclude_none=True),
                caps=json.dumps(caps),
            ),
        )
    )


def receipt(c, p, batch, submission):
    value = c.scalar(
        text(
            "SELECT receipt FROM app.analysis_submissions WHERE organization_id=:org AND batch_id=:batch AND id=:id"
        ),
        dict(org=p.organization_id, batch=batch, id=submission),
    )
    if not value:
        raise AccessDenied(404, "not_found")
    return value


def requests(request, c, p, batch, submission):
    receipt(c, p, batch, submission)
    limit, q = query(request)
    binding = [str(p.organization_id), str(batch), str(submission), "analysis_requests"]
    after = cursor(q.get("cursor"), binding, [str(submission)])
    args = dict(org=p.organization_id, submission=submission, limit=limit + 1)
    sql = "SELECT r.id,r.case_id,r.batch_id,r.case_revision_id,r.snapshot_analysis_id,r.expected_case_version::text,r.schema_version,r.business_pack_id,r.pack_version,r.created_at FROM app.analysis_requests r JOIN app.analysis_submission_requests m ON m.organization_id=r.organization_id AND m.request_id=r.id WHERE m.organization_id=:org AND m.submission_id=:submission"
    sql = sql.replace(
        "r.created_at FROM",
        "r.created_at,r.input_payload->>'snapshot_id' AS snapshot_id,r.input_payload->>'input_revision' AS input_revision,r.input_payload->>'context_generation' AS context_generation,(r.input_payload->'configuration')-'matching'-'extraction' AS configuration,r.input_payload->'configuration'->'matching'->>'mode' AS matching_mode,r.input_payload->'configuration'->'matching'->>'model' AS matching_model FROM",
    )
    if after:
        if len(after) != 1:
            raise AccessDenied(422, "invalid_case_query")
        args["after"] = identifier(after[0])
        sql += " AND r.id>:after"
    rows = [
        dict(r)
        for r in c.execute(text(sql + " ORDER BY r.id LIMIT :limit"), args).mappings()
    ]
    more = len(rows) > limit
    rows = rows[:limit]
    return dict(
        items=rows,
        next_cursor=encode([1, binding, [str(submission)], [str(rows[-1]["id"])]])
        if more
        else None,
    )


def request_metadata(c, p, batch, submission, identity):
    receipt(c, p, batch, submission)
    row = (
        c.execute(
            text(
                "SELECT r.id,r.case_id,r.batch_id,r.case_revision_id,r.snapshot_analysis_id,r.expected_case_version::text,r.schema_version,r.business_pack_id,r.pack_version,r.created_at,r.input_payload->>'snapshot_id' AS snapshot_id,r.input_payload->>'input_revision' AS input_revision,r.input_payload->>'context_generation' AS context_generation,(r.input_payload->'configuration')-'matching'-'extraction' AS configuration,r.input_payload->'configuration'->'matching'->>'mode' AS matching_mode,r.input_payload->'configuration'->'matching'->>'model' AS matching_model FROM app.analysis_requests r JOIN app.analysis_submission_requests m ON m.organization_id=r.organization_id AND m.request_id=r.id WHERE m.organization_id=:org AND m.submission_id=:submission AND r.id=:id"
            ),
            dict(org=p.organization_id, submission=submission, id=identity),
        )
        .mappings()
        .first()
    )
    if not row:
        raise AccessDenied(404, "not_found")
    return dict(row)


def execution(c, p, batch, submission):
    receipt(c, p, batch, submission)
    row = (
        c.execute(
            text("""
        SELECT count(*) AS total,
        count(*) FILTER(WHERE coalesce(j.state,'pending')='pending') AS pending,
        count(*) FILTER(WHERE j.state='running') AS running,
        count(*) FILTER(WHERE j.state='failed') AS failed,
        count(*) FILTER(WHERE j.state='completed') AS completed,
        count(*) FILTER(WHERE cs.active_request_id IS DISTINCT FROM r.id) AS superseded,
        count(*) FILTER(WHERE j.disposition='stored_unpromoted' AND cs.active_request_id=r.id AND cs.version=r.expected_case_version AND cs.rejected_at IS NULL) AS outcome_pending,
        count(*) FILTER(WHERE j.disposition='accepted') AS accepted,
        count(*) FILTER(WHERE j.disposition='historical') AS historical,
        count(*) FILTER(WHERE j.disposition='invalid') AS invalid,
        app.sync_ready() AS sync_available
        FROM app.analysis_submission_requests m
        JOIN app.analysis_requests r ON r.organization_id=m.organization_id AND r.id=m.request_id
        JOIN app.cases cs ON cs.organization_id=r.organization_id AND cs.id=r.case_id
        LEFT JOIN app.sync_jobs j ON j.organization_id=r.organization_id AND j.request_id=r.id
        WHERE m.organization_id=:org AND m.submission_id=:submission
    """),
            dict(org=p.organization_id, submission=submission),
        )
        .mappings()
        .one()
    )
    value = dict(row)
    value["reason_codes"] = list(
        c.scalars(
            text(
                "SELECT DISTINCT j.last_error FROM app.sync_jobs j JOIN app.analysis_submission_requests m ON m.organization_id=j.organization_id AND m.request_id=j.request_id WHERE m.organization_id=:org AND m.submission_id=:submission AND j.last_error IS NOT NULL ORDER BY j.last_error LIMIT 16"
            ),
            dict(org=p.organization_id, submission=submission),
        )
    )
    return value


def execution_metadata(c, org, row):
    state = (
        c.execute(
            text("""
        SELECT coalesce(j.state,'pending') AS processing,j.last_error,j.disposition,
               j.observed_at,cs.active_request_id=r.id AS active
        FROM app.analysis_requests r
        JOIN app.cases cs ON cs.organization_id=r.organization_id AND cs.id=r.case_id
        LEFT JOIN app.sync_jobs j ON j.organization_id=r.organization_id AND j.request_id=r.id
        WHERE r.organization_id=:org AND r.id=:id
    """),
            dict(org=org, id=row["id"]),
        )
        .mappings()
        .one()
    )
    return {**row, **dict(state)}


def execution_requests(request, c, p, batch, submission):
    page = requests(request, c, p, batch, submission)
    page["items"] = [
        execution_metadata(c, p.organization_id, row) for row in page["items"]
    ]
    return page
