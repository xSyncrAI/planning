"""Read-only prioritized accepted checks; no policy writes or provider calls."""

# ruff: noqa: E501
from urllib.parse import urlencode
from uuid import uuid5

from sqlalchemy import text

from src.authorization import AccessDenied
from src.case_inspection import cursor, encode, get_case, query, url
from src.contracts.business_transport import fingerprint

VERSION = "check-outcomes-v1"
# Local shared projections are already one check per case, not one per participant.
# A legacy shared check without a projection is retained explicitly, not dropped.
COHORT = """
WITH resolutions AS MATERIALIZED (
 SELECT * FROM app.current_run_resolutions(:org,:case)
), raw AS (
 SELECT x.id,x.canonical_check_id,x.line_id,coalesce(x.scope='po_line_projection',false) AS shared,
 CASE WHEN x.scope='po_line_projection' THEN 'po_line' ELSE coalesce(x.scope,'invoice') END AS scope,
 x.check_type,x.execution_state,x.result,x.reason_code,x.compared_values,
 o.category AS issue_category,d.decision_id
 FROM app.check_results x
 LEFT JOIN LATERAL (
  SELECT i.id AS issue_id,coalesce(io.scope_content->>'issue_category',i.category) AS category
  FROM app.issue_observations io JOIN app.issues i ON i.organization_id=io.organization_id AND i.id=io.issue_id
  WHERE io.organization_id=x.organization_id AND io.case_id=x.case_id AND io.check_result_id=x.id ORDER BY io.id LIMIT 1
 ) o ON true
 LEFT JOIN LATERAL (
  SELECT r.decision_id FROM resolutions r JOIN app.case_decisions cd ON cd.organization_id=:org AND cd.case_id=:case AND cd.id=r.decision_id AND cd.kind='resolve'
  WHERE r.issue_id=o.issue_id AND r.applicable ORDER BY r.decision_id LIMIT 1
 ) d ON true
 WHERE x.organization_id=:org AND x.case_id=:case AND x.result_id=:result
 UNION ALL
 SELECT x.id,x.id,NULL::uuid,true,'po_line',x.check_type,x.execution_state,x.result,x.reason_code,x.compared_values,NULL::text,NULL::uuid
 FROM app.po_line_check_results x JOIN app.analysis_requests req ON req.organization_id=x.organization_id AND req.id=:request
 AND (req.snapshot_analysis_id=x.snapshot_analysis_id OR EXISTS(SELECT 1 FROM app.business_shared_analyses bs WHERE bs.organization_id=x.organization_id AND bs.check_id=x.id AND bs.snapshot_analysis_id=req.snapshot_analysis_id))
 WHERE x.organization_id=:org AND EXISTS(SELECT 1 FROM app.check_participations cp WHERE cp.organization_id=x.organization_id AND cp.shared_check_id=x.id AND cp.case_id=:case)
 AND NOT EXISTS(SELECT 1 FROM app.check_results ck WHERE ck.organization_id=:org AND ck.case_id=:case AND ck.result_id=:result AND ck.canonical_check_id=x.id AND ck.scope='po_line_projection')
), ranked AS (
 SELECT raw.*, CASE
 WHEN execution_state<>'completed' OR result IS NULL THEN 'not_evaluated'
 WHEN result='not_applicable' THEN 'not_applicable'
 WHEN issue_category='unsupported' THEN 'not_evaluated'
 WHEN result='pass' THEN 'passed'
 WHEN result='fail' AND issue_category='business' AND decision_id IS NOT NULL AND :current THEN 'human_resolved'
 WHEN result='fail' THEN 'review_needed'
 ELSE 'not_evaluated' END AS display_state,
 count(*) OVER(PARTITION BY (canonical_check_id IS NULL),coalesce(canonical_check_id,id)) AS identity_count,
 row_number() OVER(PARTITION BY (canonical_check_id IS NULL),coalesce(canonical_check_id,id) ORDER BY id) AS identity_row
 FROM raw
), cohort AS (
 SELECT * FROM ranked WHERE identity_row=1
)
"""


def read(request, c, p, case):
    limit, q = query(request)
    row = get_case(c, p, case)
    current = bool(row["accepted_result_id"]) and not row["accepted_is_stale"]
    params = dict(
        org=p.organization_id,
        case=case,
        result=row["accepted_result_id"],
        request=row["request_id"],
        current=current,
    )
    # All queries run inside OwnerRouter's repeatable-read snapshot.
    observations = (
        c.execute(
            text(
                "SELECT decision_id,issue_id,observation_id,applicable,reason FROM app.current_run_resolutions(:org,:case) ORDER BY decision_id,issue_id"
            ),
            params,
        )
        .mappings()
        .all()
    )
    observation = fingerprint(
        [
            {k: str(v) if v is not None else None for k, v in r.items()}
            for r in observations
        ]
    )
    binding = [str(p.organization_id), str(case), VERSION]
    identity = [
        str(row["accepted_result_id"]),
        str(row["input_revision"]),
        str(row["version"]),
        current,
        observation,
    ]
    after = cursor(q.get("cursor"), binding, identity)
    offset = 0
    if after is not None:
        if (
            len(after) != 1
            or type(after[0]) is not int
            or not 0 <= after[0] <= 2147483647
        ):
            raise AccessDenied(422, "invalid_case_query")
        offset = after[0]
    totals = dict(
        c.execute(
            text(
                COHORT
                + """
 SELECT count(*)::text AS reported,
 count(*) FILTER(WHERE display_state<>'not_applicable')::text AS applicable,
 count(*) FILTER(WHERE display_state='passed')::text AS passed,
 count(*) FILTER(WHERE display_state='review_needed')::text AS review_needed,
 count(*) FILTER(WHERE display_state='not_evaluated')::text AS not_evaluated,
 count(*) FILTER(WHERE display_state='human_resolved')::text AS human_resolved,
 count(*) FILTER(WHERE display_state='not_applicable')::text AS not_applicable,
 coalesce(bool_and(canonical_check_id IS NOT NULL AND identity_count=1),true) AS complete
 FROM cohort
 """
            ),
            params,
        )
        .mappings()
        .one()
    )
    complete = totals.pop("complete")
    reason = (
        "no_accepted_analysis"
        if not row["accepted_result_id"]
        else "identity_unavailable"
        if not complete
        else "no_reported_checks"
        if totals["reported"] == "0"
        else None
    )
    available = reason is None
    reported_count = int(totals["reported"])
    if not available:
        totals = {k: None for k in totals}
    if offset and offset >= reported_count:
        raise AccessDenied(422, "invalid_case_query")
    params.update(offset=offset, limit=limit + 1)
    records = (
        c.execute(
            text(
                COHORT
                + """
 , explanation_source AS MATERIALIZED (
  SELECT payload->'findings' AS findings,payload->'case_findings' AS case_findings
  FROM app.business_explanations
  WHERE organization_id=:org AND case_id=:case AND result_id=:result
 ), explanations AS MATERIALIZED (
  SELECT f->>'check_id' AS check_id,min(f->>'sentence') AS sentence,count(*) AS explanation_count
  FROM explanation_source e,jsonb_array_elements(e.findings) f
  WHERE e.case_findings ? (f->>'check_id') GROUP BY f->>'check_id'
 )
 SELECT ck.*,ex.sentence,coalesce(ex.explanation_count,0) AS explanation_count FROM cohort ck
 LEFT JOIN explanations ex ON ex.check_id=ck.canonical_check_id::text
 ORDER BY CASE display_state WHEN 'review_needed' THEN 0 WHEN 'not_evaluated' THEN 1 WHEN 'human_resolved' THEN 2 WHEN 'passed' THEN 3 ELSE 4 END,check_type,scope,id
 OFFSET :offset LIMIT :limit
 """
            ),
            params,
        )
        .mappings()
        .all()
    )
    items = []
    for record in records[:limit]:
        r = dict(record)
        explained = r["explanation_count"] == 1 and r["sentence"] is not None
        canonical = r["canonical_check_id"]
        decision = r["decision_id"] if r["display_state"] == "human_resolved" else None
        items.append(
            dict(
                id=uuid5(case, ("shared:" if r["shared"] else "local:") + str(r["id"])),
                storage_check_id=r["id"],
                canonical_check_id=canonical,
                line_id=r["line_id"],
                shared=r["shared"],
                scope=r["scope"],
                check_type=r["check_type"],
                execution_state=r["execution_state"],
                result=r["result"],
                reason_code=r["reason_code"],
                issue_category=r["issue_category"],
                display_state=r["display_state"],
                compared=r["compared_values"] or {},
                sentence=r["sentence"][:4096] if explained else None,
                incomplete=explained and len(r["sentence"]) > 4096,
                sentence_url=url(
                    p.organization_id, case, "/values/explanations/" + str(canonical)
                )
                if explained
                else None,
                citations_url=url(p.organization_id, case, "/citations"),
                decision_id=decision,
                receipt_url=url(p.organization_id, case, "/decisions/" + str(decision))
                if decision
                else None,
            )
        )
    token = (
        encode([1, binding, identity, [offset + limit]])
        if len(records) > limit
        else None
    )
    return dict(
        projection_version=VERSION,
        organization_id=p.organization_id,
        case_id=case,
        analysis_id=row["accepted_result_id"],
        input_revision=str(row["input_revision"]),
        case_version=str(row["version"]),
        current=current,
        resolution_observation=observation,
        coverage_available=available,
        coverage_reason=reason,
        totals=totals,
        items=items,
        next_cursor=token,
        next_url=url(p.organization_id, case, "/check-outcomes")
        + "?"
        + urlencode(dict(limit=limit, cursor=token))
        if token
        else None,
    )
