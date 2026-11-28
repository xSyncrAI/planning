"""Read-only case projections under the caller's transaction authority."""

# SQL projections are kept readable as complete clauses.
# ruff: noqa: E501

import base64
import binascii
import json
import re
from datetime import datetime
from urllib.parse import urlencode
from uuid import UUID

from sqlalchemy import text

from src.authorization import AccessDenied
from src.case_models import IssueType, Status
from src.contracts.foundation import CaseState

# Only persisted rule categories/codes determine queue type, never model prose.
TYPES = {
    "price": ("price", "price_mismatch", "unit_price_vs_po"),
    "quantity": (
        "quantity",
        "quantity_mismatch",
        "receipt_coverage",
        "po_quantity_ceiling",
    ),
    "missing": (
        "missing_po",
        "missing_evidence",
        "required_evidence",
        "po_link",
        "po_line_link",
        "supplier_identity",
        "required_fields",
    ),
    "duplicate": ("duplicate", "possible_duplicate"),
    "extraction": (
        "extraction",
        "field_validation",
        "input_validation",
        "record_structure",
    ),
    "unsupported": ("unsupported",),
    "processing": ("processing",),
}
BASE = """FROM app.cases c  JOIN app.source_records s ON
s.organization_id=c.organization_id AND s.id=c.source_record_id  JOIN
app.case_revisions r ON r.organization_id=c.organization_id AND
r.case_id=c.id AND r.revision=c.input_revision  LEFT JOIN
app.analysis_results a ON a.organization_id=c.organization_id AND
a.case_id=c.id AND a.id=c.accepted_result_id  LEFT JOIN LATERAL (SELECT
d.kind,d.expected_version FROM app.case_decisions d WHERE
d.organization_id=c.organization_id AND d.case_id=c.id ORDER BY d.created_at
DESC,d.id DESC LIMIT 1) d ON true"""
# The latest decision keeps a case waiting for information only while its request
# belongs to the current input revision: its expected case version is at least
# the version the revision's correction produced (both commands serialize on
# the case lock). A request from an earlier revision remains history, and an
# accepted rerun of the corrected revision shows its own outcome. A request
# recorded after a correction, even while stale, belongs to the corrected
# revision. Queue, filters, cohort and summaries all derive status from OUTCOME.
#
# Deferred: same-revision targeted applicability. A current-revision request
# keeps waiting even when its targeted issues are absent from the accepted
# result or discharged by an applicable resolution. Evaluating resolution
# applicability per row (app.current_run_resolutions) costs a whole-case
# evaluation and exceeded the queue (5s) and summary (10s) statement budgets
# for 1,000 cases, so the queue does not read it.
#
# The predicate is reached only inside OUTCOME's CASE, after the rejected,
# pending and stale branches and only for a current awaiting-review outcome.
REQUESTED = """CASE WHEN d.kind IS DISTINCT FROM 'request_more' THEN false ELSE
d.expected_version>=coalesce((SELECT (cc.receipt->>'case_version')::bigint FROM
app.case_correction_commands cc WHERE cc.organization_id=c.organization_id AND
cc.case_id=c.id AND cc.revision_id=r.id AND cc.changed),0) END"""
OUTCOME = """CASE WHEN c.rejected_at IS NOT NULL THEN 'rejected'  WHEN
c.accepted_result_id IS NULL THEN 'pending'  WHEN (NOT app.business_current(c.organization_id,c.id)) THEN
'stale'  WHEN c.last_accepted_outcome='awaiting_review' THEN CASE WHEN ("""
OUTCOME += (
    REQUESTED
    + """) THEN 'awaiting_information' ELSE 'awaiting_review' END
 ELSE c.last_accepted_outcome END"""
)
FIELDS = (
    """c.id,c.organization_id,c.batch_id,c.source_record_id,c.created_at,
 c.business_pack_id,c.pack_version,c.input_revision,c.version,c.processing,
 c.last_accepted_outcome,c.rejected_at,(NOT app.business_current(c.organization_id,c.id)) AS accepted_is_stale,c.accepted_result_id,
 r.id AS revision_id,r.invoice_number,r.supplier_id,r.supplier_name,r.po_number,
 r.invoice_total::text,r.currency,r.invoice_date,r.remit_to_address,
 r.tax::text,r.shipping::text,r.discount::text,s.document_id,
 a.request_id,a.disposition,a.model_version,a.prompt_version,a.graph_version,
    d.kind AS last_decision,("""
    + OUTCOME
    + """)='awaiting_information' AS information_requested,
 (SELECT CASE WHEN count(*)>0 AND bool_and(x.execution_state='completed'
 AND x.result IN ('pass','fail') AND coalesce(x.compared_values->>'price_variance','') ~ '^-?[0-9]+([.][0-9]+)?$')
 THEN sum(CASE WHEN coalesce(x.compared_values->>'price_variance','') ~ '^-?[0-9]+([.][0-9]+)?$' THEN (x.compared_values->>'price_variance')::numeric END)::text ELSE NULL END
 FROM app.check_results x WHERE x.organization_id=c.organization_id AND x.result_id=c.accepted_result_id
 AND x.check_type='unit_price_vs_po' AND NOT EXISTS(SELECT 1 FROM app.check_results other
 WHERE other.organization_id=c.organization_id AND other.result_id=c.accepted_result_id
 AND other.check_type<>'unit_price_vs_po' AND other.result IS DISTINCT FROM 'pass')) AS computed_price_discrepancy"""
)


def header_sql(name):
    return (
        "CASE WHEN pdf.data IS NOT NULL THEN CASE WHEN length(pdf.data->'effective'->'header'->>'"
        + name
        + "')<=4096 THEN pdf.data->'effective'->'header'->>'"
        + name
        + "' END ELSE r."
        + name
        + "::text END"
    )


BASE += " LEFT JOIN LATERAL (SELECT app.pdf_case_snapshot(c.organization_id,c.id) AS data) pdf ON true"
FIELDS = re.sub(
    r"r\.(invoice_number|supplier_id|supplier_name|po_number|invoice_total|currency|invoice_date|remit_to_address|tax|shipping|discount)(?:::text)?(?=,)",
    lambda match: header_sql(match[1]) + " AS " + match[1],
    FIELDS,
)

# A shared check participates only in the accepted request's snapshot analysis.
CHECKS = """SELECT x.id,x.line_id,false AS
shared,x.check_type,x.execution_state,x.result,x.reason_code,  (SELECT
CASE WHEN o.scope_content->>'issue_category' IN ('business','input','unsupported') THEN o.scope_content->>'issue_category' ELSE i.category END FROM app.issue_observations o JOIN app.issues i ON
i.organization_id=o.organization_id AND i.id=o.issue_id  WHERE
o.organization_id=x.organization_id AND o.check_result_id=x.id ORDER BY i.id
LIMIT 1) AS issue_category  FROM app.check_results x WHERE
x.organization_id=:org AND x.case_id=:case AND x.result_id=:result AND coalesce(x.scope,'')<>'po_line_projection' UNION
ALL  SELECT
x.id,NULL::uuid,true,x.check_type,x.execution_state,x.result,x.reason_code,NULL::text
FROM app.po_line_check_results x JOIN app.analysis_requests req ON
req.organization_id=x.organization_id AND
(req.snapshot_analysis_id=x.snapshot_analysis_id OR EXISTS(SELECT 1 FROM app.business_shared_analyses bs WHERE bs.organization_id=x.organization_id AND bs.check_id=x.id AND bs.snapshot_analysis_id=req.snapshot_analysis_id)) AND req.id=:request  WHERE
x.organization_id=:org AND EXISTS(SELECT 1 FROM app.check_participations p
WHERE p.organization_id=x.organization_id AND p.shared_check_id=x.id AND
p.case_id=:case)"""


def identifier(value):
    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise AccessDenied(404, "not_found") from None


def url(org, case=None, suffix=""):
    return f"/api/v1/organizations/{org}/cases" + (f"/{case}" if case else "") + suffix


def encode(value):
    return base64.urlsafe_b64encode(
        json.dumps(value, separators=(",", ":")).encode()
    ).decode()


def query(request, *, filters=False, fragment=False):
    q = dict(request.query_params)
    allowed = {"offset"} if fragment else {"limit", "cursor"}
    if filters:
        allowed |= {"status", "cohort", "type", "supplier_id", "batch_id", "q"}
    try:
        if set(q) - allowed or len(request.query_params.multi_items()) != len(q):
            raise ValueError()
        raw = q.get("offset" if fragment else "limit", "0" if fragment else "25")
        if not raw.isascii() or not raw.isdecimal():
            raise ValueError()
        n = int(raw)
        if fragment:
            if not 0 <= n <= 2147483647:
                raise ValueError()
            return n
        if not 1 <= n <= 100:
            raise ValueError()
        if len(q.get("cursor", "")) > 4096 or ("cursor" in q and not q["cursor"]):
            raise ValueError()
        if any("\x00" in v for v in q.values()):
            raise ValueError()
        if filters:
            if "cohort" in q and (q["cohort"] != "review_required" or "status" in q):
                raise ValueError()
            if "status" in q and q["status"] not in Status.__args__:
                raise ValueError()
            if "type" in q and q["type"] not in IssueType.__args__:
                raise ValueError()
            if "batch_id" in q:
                q["batch_id"] = str(UUID(q["batch_id"]))
            if "supplier_id" in q and not 1 <= len(q["supplier_id"]) <= 2048:
                raise ValueError()
            if "q" in q and (not 1 <= len(q["q"]) <= 200 or "\x00" in q["q"]):
                raise ValueError()
        return n, q
    except (ValueError, TypeError, AttributeError):
        raise AccessDenied(422, "invalid_case_query") from None


def cursor(token, binding, identity=None):
    if token is None:
        return None
    try:
        v = json.loads(base64.b64decode(token, altchars=b"-_", validate=True))
        if not isinstance(v, list) or len(v) != 4 or v[0] != 1 or v[1] != binding:
            raise ValueError()
        if v[2] != identity:
            raise AccessDenied(409, "version_conflict")
        if not isinstance(v[3], list):
            raise ValueError()
        return v[3]
    except (
        ValueError,
        TypeError,
        AttributeError,
        binascii.Error,
        UnicodeError,
        RecursionError,
    ):
        raise AccessDenied(422, "invalid_case_query") from None


def state(row):
    last = row["last_accepted_outcome"] if row["accepted_result_id"] else None
    freshness = ("stale" if row["accepted_is_stale"] else "current") if last else None
    outcome = (
        "rejected"
        if row["rejected_at"]
        else None
        if freshness == "stale"
        else last or "pending"
    )
    # CaseState validates the shared semantics, including rejection precedence.
    validated = CaseState.model_validate(
        dict(
            case_id=str(row["id"]),
            case_version=str(row["version"]),
            input_revision=str(row["input_revision"]),
            batch_context_version="1",
            processing=row["processing"],
            analysis_freshness=freshness,
            current_outcome=outcome,
            last_accepted_outcome=last,
            can_close=outcome in ("auto_cleared", "human_resolved")
            and freshness == "current",
        )
    )
    values = validated.model_dump(
        include={
            "processing",
            "analysis_freshness",
            "current_outcome",
            "last_accepted_outcome",
            "can_close",
        }
    )
    return values


def project(row):
    result = dict(row)
    result.pop("pdf_snapshot", None)
    result["state"] = state(row)
    result["version"] = str(row["version"])
    result["input_revision"] = str(row["input_revision"])
    result["status"] = (
        "stale"
        if result["state"]["analysis_freshness"] == "stale"
        else result["state"]["current_outcome"]
    )
    if row["rejected_at"]:
        result["status"] = "rejected"
    elif result["status"] == "awaiting_review" and row["information_requested"]:
        result["status"] = "awaiting_information"
    # Only supported price observations are summed. Shared quantity and other
    # overlapping/unknown issues do not become a fabricated combined exposure.
    result["discrepancy"] = (
        row.get("computed_price_discrepancy") if not row["accepted_is_stale"] else None
    )
    return result


def one(c, sql, params):
    return c.execute(text(sql), params).mappings().first()


def get_case(c, p, case):
    row = one(
        c,
        "SELECT "
        + FIELDS
        + ",pdf.data AS pdf_snapshot "
        + BASE
        + " WHERE c.organization_id=:org AND c.id=:case",
        dict(org=p.organization_id, case=case),
    )
    if not row:
        raise AccessDenied(404, "not_found")
    if row["accepted_result_id"] and (
        row["disposition"] != "accepted" or row["last_accepted_outcome"] is None
    ):
        raise AccessDenied(503, "dependency_unavailable")
    return dict(row)


def type_predicate(kind, params, prefix="t"):
    """Canonical accepted-check filter shared by queue and summary reads."""
    codes = TYPES[kind]
    predicates = []
    for i, code in enumerate(codes):
        params[f"{prefix}{i}"] = code
        predicates.append(f"(t.check_type=:{prefix}{i} OR t.reason_code=:{prefix}{i})")
    special = (
        "t.execution_state='processing_failed'"
        if kind == "processing"
        else "t.issue_category='input'"
        if kind == "extraction"
        else "t.issue_category='unsupported'"
        if kind == "unsupported"
        else "false"
    )
    checks = (
        CHECKS.replace(":case", "c.id")
        .replace(":result", "c.accepted_result_id")
        .replace(":request", "a.request_id")
    )
    execution = (
        "(t.result IN ('fail','unable_to_evaluate') OR t.execution_state='processing_failed')"
        if kind == "processing"
        else "t.execution_state='completed' AND t.result IN ('fail','unable_to_evaluate')"
    )
    return f"NOT (NOT app.business_current(c.organization_id,c.id)) AND EXISTS(SELECT 1 FROM ({checks}) t WHERE ({execution}) AND ({' OR '.join(predicates)} OR {special}))"


def selection_sql(filters, org):
    params = dict(org=org)
    where = " WHERE c.organization_id=:org"
    for key, expr in [
        ("supplier_id", header_sql("supplier_id")),
        ("batch_id", "c.batch_id"),
        ("status", OUTCOME),
    ]:
        if key in filters:
            where += f" AND ({expr})=:{key}"
            params[key] = UUID(filters[key]) if key == "batch_id" else filters[key]
    if "cohort" in filters:
        where += f" AND ({OUTCOME}) IN ('awaiting_review','awaiting_information')"
    if "q" in filters:
        params["q"] = (
            "%"
            + filters["q"].replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
            + "%"
        )
        where += (
            " AND ("
            + " OR ".join(
                header_sql(n) + " ILIKE :q"
                for n in ("invoice_number", "supplier_name", "supplier_id", "po_number")
            )
            + ")"
        )
    if "type" in filters:
        where += " AND " + type_predicate(filters["type"], params)
    return where, params


def list_cases(request, c, p):
    limit, q = query(request, filters=True)
    filters = {k: v for k, v in q.items() if k not in ("cursor", "limit")}
    binding = [str(p.organization_id), "cases", filters]
    after = cursor(q.get("cursor"), binding)
    where, params = selection_sql(filters, p.organization_id)
    params["limit"] = limit + 1
    count_where = where
    if after is not None:
        try:
            if len(after) != 2:
                raise ValueError()
            dt = datetime.fromisoformat(after[0])
            ident = UUID(after[1])
            if dt.tzinfo is None:
                raise ValueError()
        except (ValueError, TypeError, AttributeError):
            raise AccessDenied(422, "invalid_case_query") from None
        params.update(date=dt, ident=ident)
        where += " AND (c.created_at,c.id)<(:date,:ident)"
    total_count = str(
        c.execute(text("SELECT count(*) " + BASE + count_where), params).scalar_one()
    )
    rows = [
        dict(r)
        for r in c.execute(
            text(
                "SELECT "
                + FIELDS
                + " "
                + BASE
                + where
                + " ORDER BY c.created_at DESC,c.id DESC LIMIT :limit"
            ),
            params,
        ).mappings()
    ]
    from src.review_projection import enrich

    enrich(c, p, rows[:limit])
    token = None
    if len(rows) > limit:
        last = rows[limit - 1]
        token = encode(
            [1, binding, None, [last["created_at"].isoformat(), str(last["id"])]]
        )
    return dict(
        total_count=total_count,
        items=[project(r) for r in rows[:limit]],
        next_cursor=token,
        next_url=url(p.organization_id)
        + "?"
        + urlencode({**filters, "limit": limit, "cursor": token})
        if token
        else None,
    )


def collection(request, c, p, row, kind, *, initial=False):
    limit, q = (25, {}) if initial else query(request)
    case = row["id"]
    org = p.organization_id
    identity = [str(row["revision_id"]), str(row["accepted_result_id"]), row["version"]]
    binding = [str(org), str(case), kind]
    after = cursor(q.get("cursor"), binding, identity)
    params = dict(
        org=org,
        case=case,
        revision=row["revision_id"],
        result=row["accepted_result_id"],
        request=row["request_id"],
        limit=limit + 1,
    )
    if kind == "lines":
        sql = """SELECT
x.id,x.line_id,x.line_number,x.po_line_number,x.item_code,x.quantity::text,x.unit,x.unit_price::text,x.line_amount::text
FROM app.case_line_revisions x WHERE x.organization_id=:org AND
x.case_id=:case AND x.case_revision_id=:revision"""
    elif kind == "checks":
        sql = "SELECT * FROM (" + CHECKS + ") x WHERE true"
    elif kind == "history":
        sql = """SELECT
x.id,x.created_at,x.event_type,x.actor_id,x.request_id,x.decision_id,d.kind
AS decision_kind FROM app.case_events x LEFT JOIN app.case_decisions d ON
d.organization_id=x.organization_id AND d.case_id=x.case_id AND
d.id=x.decision_id WHERE x.organization_id=:org AND x.case_id=:case"""
    elif kind == "participations":
        sql = """SELECT x.id,x.shared_check_id,x.line_id,x.demand_class,x.quantity::text FROM
app.check_participations x JOIN app.po_line_check_results sc ON
sc.organization_id=x.organization_id AND sc.id=x.shared_check_id JOIN
app.analysis_requests req ON req.organization_id=sc.organization_id AND
(req.snapshot_analysis_id=sc.snapshot_analysis_id OR EXISTS(SELECT 1 FROM app.business_shared_analyses bs WHERE bs.organization_id=sc.organization_id AND bs.check_id=sc.id AND bs.snapshot_analysis_id=req.snapshot_analysis_id)) AND req.id=:request WHERE
x.organization_id=:org AND x.case_id=:case"""
    elif kind == "citations":
        sql = """SELECT
x.id,x.document_id,x.field_path,x.location_kind,x.record_number,x.column_name,x.page,x.header_name,x.char_start,x.char_end,x.method
FROM app.field_provenance x WHERE x.organization_id=:org AND (
x.case_revision_id=:revision OR EXISTS(SELECT 1 FROM app.case_line_revisions
l WHERE l.organization_id=x.organization_id AND l.id=x.line_revision_id AND
l.case_revision_id=:revision)         OR EXISTS(SELECT 1 FROM
app.evidence_links e WHERE e.organization_id=x.organization_id AND
e.id=x.evidence_link_id AND e.case_id=:case)         OR EXISTS(SELECT 1 FROM
app.check_results ck WHERE ck.organization_id=x.organization_id AND
ck.id=x.check_result_id AND ck.case_id=:case AND ck.result_id=:result)
OR EXISTS(SELECT 1 FROM app.check_participations cp JOIN
app.po_line_check_results sc ON sc.organization_id=cp.organization_id AND
sc.id=cp.shared_check_id JOIN app.analysis_requests req ON
req.organization_id=sc.organization_id AND
(req.snapshot_analysis_id=sc.snapshot_analysis_id OR EXISTS(SELECT 1 FROM app.business_shared_analyses bs WHERE bs.organization_id=sc.organization_id AND bs.check_id=sc.id AND bs.snapshot_analysis_id=req.snapshot_analysis_id)) WHERE
cp.organization_id=x.organization_id AND cp.case_id=:case AND
cp.shared_check_id=x.shared_check_id AND req.id=:request))"""
    elif kind == "evidence":
        sql = """SELECT * FROM (         SELECT s.id,'source'::text AS state,NULL::text AS
method,s.document_id,s.id AS source_record_id,s.record_kind FROM app.source_records s
WHERE s.organization_id=:org AND s.id=:source         UNION ALL SELECT
e.id,e.state,e.method,s.document_id,s.id,s.record_kind FROM app.evidence_links e
JOIN LATERAL (         SELECT v.source_record_id FROM app.supplier_versions
v WHERE v.organization_id=e.organization_id AND v.id=e.supplier_version_id
UNION ALL SELECT v.source_record_id FROM app.purchase_order_versions v WHERE
v.organization_id=e.organization_id AND v.id=e.po_version_id         UNION
ALL SELECT po.source_record_id FROM app.purchase_order_line_versions v JOIN
app.purchase_order_versions po ON po.organization_id=v.organization_id AND
po.id=v.po_version_id WHERE v.organization_id=e.organization_id AND
v.id=e.po_line_version_id         UNION ALL SELECT sr.source_record_id FROM
app.receipt_line_versions v JOIN app.source_rows sr ON
sr.organization_id=v.organization_id AND sr.id=v.source_row_id WHERE
v.organization_id=e.organization_id AND v.id=e.receipt_version_id
UNION ALL SELECT v.source_record_id FROM app.email_versions v WHERE
v.organization_id=e.organization_id AND v.id=e.email_version_id         ) v
ON true JOIN app.source_records s ON s.organization_id=e.organization_id AND
s.id=v.source_record_id WHERE e.organization_id=:org AND e.case_id=:case
AND EXISTS(SELECT 1 FROM app.case_revision_evidence_links m WHERE m.organization_id=e.organization_id AND m.case_id=e.case_id AND m.revision_id=:revision AND m.link_id=e.id)) x
WHERE true"""
        params["source"] = row["source_record_id"]
    else:
        raise AccessDenied(404, "not_found")
    discriminator = (
        "x.shared"
        if kind == "checks"
        else "(x.state='source')"
        if kind == "evidence"
        else None
    )
    if after is not None:
        try:
            if kind == "history":
                if len(after) != 2:
                    raise ValueError()
                params["date"] = datetime.fromisoformat(after[0])
                params["after"] = UUID(after[1])
                if params["date"].tzinfo is None:
                    raise ValueError()
                sql += " AND (x.created_at,x.id)>(:date,:after)"
            elif discriminator:
                if len(after) != 2 or type(after[1]) is not bool:
                    raise ValueError()
                params["after"] = UUID(after[0])
                params["origin"] = after[1]
                sql += f" AND (x.id,{discriminator})>(:after,:origin)"
            else:
                if len(after) != 1:
                    raise ValueError()
                params["after"] = UUID(after[0])
                sql += " AND x.id>:after"
        except (TypeError, ValueError, AttributeError):
            raise AccessDenied(422, "invalid_case_query") from None
    sql += (
        " ORDER BY "
        + (
            "x.created_at,x.id"
            if kind == "history"
            else "x.id," + discriminator
            if discriminator
            else "x.id"
        )
        + " LIMIT :limit"
    )
    rows = [dict(r) for r in c.execute(text(sql), params).mappings()]
    token = None
    if len(rows) > limit:
        last = rows[limit - 1]
        key = (
            [last["created_at"].isoformat(), str(last["id"])]
            if kind == "history"
            else [str(last["id"])]
        )
        if discriminator:
            key.append(
                last["shared"] if kind == "checks" else last["state"] == "source"
            )
        token = encode([1, binding, identity, key])
    for item in rows[:limit]:
        base = url(org, case)
        if kind == "lines":
            snapshot = row.get("pdf_snapshot")
            if snapshot:
                effective = next(
                    (
                        line
                        for line in snapshot["effective"]["lines"]
                        if line["line_id"] == str(item["line_id"])
                    ),
                    None,
                )
                if effective:
                    for name in (
                        "line_number",
                        "po_line_number",
                        "item_code",
                        "quantity",
                        "unit",
                        "unit_price",
                        "line_amount",
                    ):
                        value = effective.get(name)
                        item[name] = (
                            value
                            if name in {"line_number", "po_line_number"}
                            or value is None
                            else str(value)
                            if len(str(value)) <= 4096
                            else None
                        )
            item["classifications_url"] = base + f"/values/lines/{item['id']}"
        elif kind == "checks":
            item["compared_values_url"] = (
                base
                + f"/values/{'shared' if item['shared'] else 'checks'}/{item['id']}"
            )
            item["citations_url"] = base + "/citations"
        elif kind == "history":
            item["rationale_url"] = (
                base + f"/values/decisions/{item['decision_id']}"
                if item["decision_id"]
                else None
            )
        elif kind == "evidence":
            item["content_url"] = (
                f"/api/v1/organizations/{org}/documents/{item['document_id']}/content"
            )
            item["provenance_url"] = (
                f"/api/v1/organizations/{org}/documents/{item['document_id']}/provenance"
            )
        elif kind == "citations":
            item["text_url"] = base + f"/values/citations/{item['id']}"
            item["document_provenance_url"] = (
                f"/api/v1/organizations/{org}/documents/{item['document_id']}/provenance"
                if item["document_id"]
                else None
            )
    return dict(
        context=dict(
            input_revision=str(row["input_revision"]),
            case_version=str(row["version"]),
            accepted_result_id=row["accepted_result_id"],
            analysis_current=bool(row["accepted_result_id"])
            and not row["accepted_is_stale"],
        ),
        items=rows[:limit],
        next_cursor=token,
        next_url=url(org, case, "/" + kind)
        + "?"
        + urlencode(dict(limit=limit, cursor=token))
        if token
        else None,
    )


def detail(request, c, p, case):
    query(
        request
    )  # Detail permits bounded page parameters only; continuation belongs to its collection.
    if request.query_params:
        raise AccessDenied(422, "invalid_case_query")
    row = get_case(c, p, case)
    from src.review_projection import enrich

    enrich(c, p, [row])
    result = project(row)
    result["accepted_analysis"] = (
        dict(
            id=row["accepted_result_id"],
            request_id=row["request_id"],
            disposition=row["disposition"],
            model_version=row["model_version"],
            prompt_version=row["prompt_version"],
            graph_version=row["graph_version"],
            current=not row["accepted_is_stale"],
        )
        if row["accepted_result_id"]
        else None
    )
    result["classifications_url"] = url(
        p.organization_id, case, f"/values/revisions/{row['revision_id']}"
    )
    for kind in ("lines", "checks", "evidence", "history"):
        result[kind] = collection(request, c, p, row, kind, initial=True)
    result["extraction_url"] = (
        url(p.organization_id, case, "/extraction") if row.get("pdf_snapshot") else None
    )
    result["participations_url"] = url(p.organization_id, case, "/participations")
    result["citations_url"] = url(p.organization_id, case, "/citations")
    return result


def fragment(request, c, p, row, kind, ident):
    """Fragment exact selected data, not analysis payloads or arbitrary event metadata."""
    offset = query(request, fragment=True)
    params = dict(
        org=p.organization_id,
        case=row["id"],
        id=ident,
        revision=row["revision_id"],
        result=row["accepted_result_id"],
        request=row["request_id"],
        offset=offset + 1,
    )
    if kind == "revisions":
        sql = """SELECT classifications::text AS value FROM app.case_revisions WHERE
organization_id=:org AND case_id=:case AND id=:id AND id=:revision"""
        encoding = "json"
    elif kind == "lines":
        sql = """SELECT classifications::text AS value FROM app.case_line_revisions WHERE
organization_id=:org AND case_id=:case AND id=:id AND
case_revision_id=:revision"""
        encoding = "json"
    elif kind == "checks":
        sql = """SELECT compared_values::text AS value FROM app.check_results WHERE
organization_id=:org AND case_id=:case AND id=:id AND result_id=:result"""
        encoding = "json"
    elif kind == "shared":
        sql = """SELECT x.compared_values::text AS value FROM app.po_line_check_results x
JOIN app.analysis_requests req ON req.organization_id=x.organization_id AND
(req.snapshot_analysis_id=x.snapshot_analysis_id OR EXISTS(SELECT 1 FROM app.business_shared_analyses bs WHERE bs.organization_id=x.organization_id AND bs.check_id=x.id AND bs.snapshot_analysis_id=req.snapshot_analysis_id)) AND req.id=:request WHERE
x.organization_id=:org AND x.id=:id AND EXISTS(SELECT 1 FROM
app.check_participations p WHERE p.organization_id=x.organization_id AND
p.case_id=:case AND p.shared_check_id=x.id)"""
        encoding = "json"
    elif kind == "decisions":
        sql = """SELECT rationale AS value FROM app.case_decisions WHERE organization_id=:org
AND case_id=:case AND id=:id"""
        encoding = "text"
    elif kind == "explanations":
        sql = """SELECT f->>'sentence' AS value FROM app.business_explanations e,
jsonb_array_elements(e.payload->'findings') f WHERE e.organization_id=:org
AND e.case_id=:case AND e.result_id=:result AND f->>'check_id'=CAST(:id AS text)
AND e.payload->'case_findings' ? (f->>'check_id')"""
        encoding = "text"
    elif kind == "citations":
        # Reuse the exact authorized citation relation without an unbounded list.
        # Check membership directly against the same case associations.
        sql = """SELECT x.text_raw AS value FROM app.field_provenance x WHERE
x.organization_id=:org AND x.id=:id AND (x.case_revision_id=:revision OR
EXISTS(SELECT 1 FROM app.case_line_revisions l WHERE
l.organization_id=x.organization_id AND l.id=x.line_revision_id AND
l.case_revision_id=:revision) OR EXISTS(SELECT 1 FROM app.evidence_links e
WHERE e.organization_id=x.organization_id AND e.id=x.evidence_link_id AND
e.case_id=:case) OR EXISTS(SELECT 1 FROM app.check_results ck WHERE
ck.organization_id=x.organization_id AND ck.id=x.check_result_id AND
ck.case_id=:case AND ck.result_id=:result) OR EXISTS(SELECT 1 FROM
app.check_participations cp JOIN app.po_line_check_results sc ON
sc.organization_id=cp.organization_id AND sc.id=cp.shared_check_id JOIN
app.analysis_requests req ON req.organization_id=sc.organization_id AND
(req.snapshot_analysis_id=sc.snapshot_analysis_id OR EXISTS(SELECT 1 FROM app.business_shared_analyses bs WHERE bs.organization_id=sc.organization_id AND bs.check_id=sc.id AND bs.snapshot_analysis_id=req.snapshot_analysis_id)) WHERE
cp.organization_id=x.organization_id AND cp.case_id=:case AND
cp.shared_check_id=x.shared_check_id AND req.id=:request))"""
        encoding = "text"
    else:
        raise AccessDenied(404, "not_found")
    # Reject forbidden private/evaluation keys even when nested inside selected
    # business JSON. Do not sanitize by silently dropping part of a comparison.
    reserved = (
        '(?i)"(password|token|secret|credentials|storage_key|private_path|'
        "fixture_id|family_id|split|generator_seed|expected_outcome|"
        'ground_truth|labels)"[[:space:]]*:'
    )
    params["reserved"] = reserved
    # Slice in PostgreSQL, avoiding loading an unbounded JSON/text value in Python.
    value = one(
        c,
        "SELECT substring(value FROM :offset FOR 4096) AS chunk,length(value) AS size, "
        + ("value ~ :reserved" if encoding == "json" else "false")
        + " AS unsafe FROM ("
        + sql
        + ") v",
        params,
    )
    if value is None:
        raise AccessDenied(404, "not_found")
    if value["unsafe"]:
        raise AccessDenied(503, "dependency_unavailable")
    size = value["size"] or 0
    if offset > size:
        raise AccessDenied(422, "invalid_case_query")
    next_offset = offset + 4096 if size > offset + 4096 else None
    return dict(
        text=value["chunk"] or "",
        offset=offset,
        next_offset=next_offset,
        next_url=url(p.organization_id, row["id"], f"/values/{kind}/{ident}")
        + "?"
        + urlencode(dict(offset=next_offset))
        if next_offset
        else None,
        encoding=encoding,
    )
