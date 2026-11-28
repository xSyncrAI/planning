"""Bounded read-only review presentation over existing authorized observations."""

# SQL expressions remain together for review.
# ruff: noqa: E501
from types import SimpleNamespace
from uuid import UUID

from sqlalchemy import text
from starlette.datastructures import QueryParams

from src.authorization import AccessDenied
from src.case_inspection import (
    BASE,
    FIELDS,
    OUTCOME,
    TYPES,
    collection,
    get_case,
    project,
    query,
    selection_sql,
)
from src.check_outcomes import COHORT


def enrich(c, p, rows):
    """One aggregate statement for the selected page; no detail or value fan-out."""
    if not rows:
        return
    params = {"org": p.organization_id}
    values = []
    for i, row in enumerate(rows):
        values.append(
            f"(CAST(:id{i} AS uuid),CAST(:result{i} AS uuid),CAST(:request{i} AS uuid),CAST(:current{i} AS boolean))"
        )
        params.update(
            {
                f"id{i}": row["id"],
                f"result{i}": row["accepted_result_id"],
                f"request{i}": row["request_id"],
                f"current{i}": bool(row["accepted_result_id"])
                and not row["accepted_is_stale"],
            }
        )
    cohort = (
        COHORT.replace(":case", "selected.id")
        .replace(":result", "selected.result_id")
        .replace(":request", "selected.request_id")
        .replace(":current", "selected.current")
    )
    classification = "CASE WHEN issue_category='unsupported' THEN 'unsupported' WHEN issue_category='input' THEN 'extraction' WHEN execution_state='processing_failed' THEN 'processing' WHEN check_type='duplicate_detection' THEN 'duplicate' "
    for kind, codes in TYPES.items():
        # Codes are fixed source constants, never request text.
        literals = ",".join("'" + code + "'" for code in codes)
        classification += f"WHEN check_type IN ({literals}) OR reason_code IN ({literals}) THEN '{kind}' "
    classification += "ELSE 'other' END"
    sql = (
        "WITH selected(id,result_id,request_id,current) AS (VALUES "
        + ",".join(values)
        + ") SELECT selected.id,summary.* FROM selected CROSS JOIN LATERAL ("
        + cohort
        + """
 SELECT count(*)::text AS reported,
 count(*) FILTER(WHERE display_state='passed')::text AS passed,
 count(*) FILTER(WHERE display_state='review_needed')::text AS review_needed,
 count(*) FILTER(WHERE display_state='not_evaluated')::text AS not_evaluated,
 count(*) FILTER(WHERE display_state='human_resolved')::text AS human_resolved,
 coalesce(bool_and(canonical_check_id IS NOT NULL AND identity_count=1),true) AS complete,
 ARRAY(SELECT DISTINCT """
        + classification
        + """ FROM cohort WHERE display_state IN ('review_needed','not_evaluated','human_resolved') ORDER BY 1) AS categories
 FROM cohort) summary"""
    )
    summaries = {str(r["id"]): dict(r) for r in c.execute(text(sql), params).mappings()}
    for row in rows:
        summary = summaries[str(row["id"])]
        reason = (
            "no_accepted_analysis"
            if not row["accepted_result_id"]
            else "identity_unavailable"
            if not summary["complete"]
            else "no_reported_checks"
            if summary["reported"] == "0"
            else None
        )
        row["reconciliation_result"] = dict(
            projection_version="queue-result-v1",
            available=reason is None,
            reason=reason,
            analysis_id=row["accepted_result_id"],
            current=bool(row["accepted_result_id"]) and not row["accepted_is_stale"],
            categories=summary["categories"] if reason is None else [],
            totals={
                key: summary[key] if reason is None else None
                for key in (
                    "reported",
                    "passed",
                    "review_needed",
                    "not_evaluated",
                    "human_resolved",
                )
            },
        )


def read_context(request, c, p):
    if set(request.query_params) & {"limit", "cursor"}:
        raise AccessDenied(422, "invalid_case_query")
    _, filters = query(request, filters=True)
    where, params = selection_sql(filters, p.organization_id)
    # Independent of the table cursor, but intersecting all effective filters.
    selected = (
        c.execute(
            text(
                "SELECT "
                + FIELDS
                + " "
                + BASE
                + where
                + " AND ("
                + OUTCOME
                + ")='awaiting_review' ORDER BY c.created_at DESC,c.id DESC LIMIT 1"
            ),
            params,
        )
        .mappings()
        .first()
    )
    rows = [dict(selected)] if selected else []
    enrich(c, p, rows)
    candidate = project(rows[0]) if rows else None
    evidence = []
    more_sources = False
    if candidate:
        row = get_case(c, p, candidate["id"])
        sources = collection(
            SimpleNamespace(query_params=QueryParams("limit=4")), c, p, row, "evidence"
        )
        evidence = sources["items"]
        more_sources = sources["next_url"] is not None
    batch_id = (
        UUID(filters["batch_id"])
        if "batch_id" in filters
        else candidate["batch_id"]
        if candidate
        else None
    )
    batch_context = None
    if batch_id:
        # Batch identity and totals are whole-batch, never the filtered queue subset.
        batch = (
            c.execute(
                text(
                    "SELECT id,name,state FROM app.batches WHERE organization_id=:org AND id=:batch"
                ),
                dict(org=p.organization_id, batch=batch_id),
            )
            .mappings()
            .first()
        )
        if not batch:
            raise AccessDenied(404, "not_found")
        counts = (
            c.execute(
                text(
                    "SELECT count(*)::text AS total,count(*) FILTER(WHERE c.processing='completed')::text AS completed,count(*) FILTER(WHERE c.processing='failed')::text AS failed,count(*) FILTER(WHERE ("
                    + OUTCOME
                    + ") IN ('awaiting_review','awaiting_information'))::text AS review "
                    + BASE
                    + " WHERE c.organization_id=:org AND c.batch_id=:batch"
                ),
                dict(org=p.organization_id, batch=batch_id),
            )
            .mappings()
            .one()
        )
        batch_context = (
            dict(batch)
            | dict(counts)
            | {
                "basis": "selected_batch"
                if "batch_id" in filters
                else "suggested_review_batch"
            }
        )
    return dict(
        projection_version="review-context-v1",
        organization_id=p.organization_id,
        observed_at=c.scalar(text("SELECT transaction_timestamp()")),
        filters=filters,
        selection_basis="first_actionable_in_server_order",
        availability="available" if candidate else "no_actionable_matches",
        candidate=candidate,
        evidence=evidence,
        more_sources=more_sources,
        batch=batch_context,
    )
