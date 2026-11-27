"""Bounded owner discovery for existing correction relationships; no writes."""

# Complete SQL clauses are intentionally kept together for review.
# ruff: noqa: E501
from types import SimpleNamespace
from urllib.parse import urlencode
from uuid import UUID

from starlette.datastructures import QueryParams

from src import case_corrections as policy
from src.authorization import AccessDenied
from src.case_inspection import cursor, encode, get_case, query


def query_id(value):
    try:
        parsed = UUID(value)
        if str(parsed) != value:
            raise ValueError()
        return parsed
    except (ValueError, TypeError, AttributeError):
        raise AccessDenied(422, "invalid_case_query") from None


def parameters(request, relation=None):
    q = dict(request.query_params)
    allowed = (
        {"line_id", "limit", "cursor"}
        if relation
        else {"relation", "line_id", "q", "limit", "cursor"}
    )
    if set(q) - allowed or len(request.query_params.multi_items()) != len(q):
        raise AccessDenied(422, "invalid_case_query")
    relation = relation or q.get("relation")
    if relation not in policy.RELATIONS:
        raise AccessDenied(422, "invalid_case_query")
    line = query_id(q["line_id"]) if "line_id" in q else None
    if (relation in {"po_line", "receipt"}) != (line is not None):
        raise AccessDenied(422, "invalid_case_query")
    search = q.get("q", "")
    if "q" in q and (not 1 <= len(search) <= 200 or "\x00" in search):
        raise AccessDenied(422, "invalid_case_query")
    limit, _ = query(
        SimpleNamespace(
            query_params=QueryParams(
                {k: v for k, v in q.items() if k in {"limit", "cursor"}}
            )
        )
    )
    return q, relation, line, search, limit


def scope(c, p, case, relation, line):
    policy.owner(p)
    row = get_case(c, p, case)
    generation = policy.scalar(
        c,
        "SELECT context_generation FROM app.batches WHERE organization_id=:org AND id=:batch",
        org=p.organization_id,
        batch=row["batch_id"],
    )
    revision = policy.rows(
        c,
        "SELECT * FROM app.case_revisions WHERE organization_id=:org AND id=:rev",
        org=p.organization_id,
        rev=row["revision_id"],
    )[0]
    lines = (
        policy.rows(
            c,
            "SELECT * FROM app.case_line_revisions WHERE organization_id=:org AND case_revision_id=:rev AND line_id=:line",
            org=p.organization_id,
            rev=row["revision_id"],
            line=line,
        )
        if line
        else []
    )
    if line and not lines:
        raise AccessDenied(404, "not_found")
    links = policy.effective_links(c, p.organization_id, case, row["revision_id"])
    confirmed_pos = [
        x["po_version_id"]
        for x in links
        if x.get("po_version_id") and x["state"] == "confirmed"
    ]
    po = confirmed_pos[0] if len(confirmed_pos) == 1 else None
    context = dict(
        case_id=case,
        case_version=str(row["version"]),
        input_revision=str(row["input_revision"]),
        batch_context_generation=str(generation),
        relation=relation,
        line_id=line,
    )
    return row, revision, lines[0] if lines else {}, links, po, context


def confirmation(c, org, batch, relation, target, header, line, po):
    if not isinstance(target.get("classifications"), dict):
        raise AccessDenied(503, "dependency_unavailable")
    if any(
        v
        in {"malformed", "excess_precision", "out_of_range", "unsupported", "conflict"}
        for v in target.get("classifications", {}).values()
        if isinstance(v, str)
    ):
        return False, "invalid_interpretation"
    if not policy.unambiguous(c, org, batch, relation, target):
        return False, "ambiguous_reference"
    if not policy.compatible(relation, target, header, line, po):
        return False, "incompatible_reference"
    return True, None


def joins(relation):
    if relation in {"po_line", "receipt"}:
        return "JOIN app.source_rows sr ON sr.organization_id=v.organization_id AND sr.id=v.source_row_id JOIN app.source_records s ON s.organization_id=sr.organization_id AND s.id=sr.source_record_id"
    return "JOIN app.source_records s ON s.organization_id=v.organization_id AND s.id=v.source_record_id"


def page(request, q, context, items, limit, binding, identity):
    visible = items[:limit]
    token = (
        encode([1, binding, identity, [str(visible[-1]["id"])]])
        if len(items) > limit
        else None
    )
    args = {k: v for k, v in q.items() if k != "cursor"}
    args["limit"] = str(limit)
    if token:
        args["cursor"] = token
    return dict(
        context=context,
        items=visible,
        next_cursor=token,
        next_url=request.url.path + "?" + urlencode(args) if token else None,
    )


def boundary(token, binding, identity):
    value = cursor(token, binding, identity)
    if value is None:
        return None
    if len(value) != 1 or not isinstance(value[0], str):
        raise AccessDenied(422, "invalid_case_query")
    return query_id(value[0])


def discover(request, c, p, case, relation=None, target_id=None):
    policy.owner(p)
    q, relation, line_id, search, limit = parameters(request, relation)
    row, header, line, links, po, context = scope(c, p, case, relation, line_id)
    binding = [
        str(p.organization_id),
        str(case),
        relation,
        str(line_id),
        search,
        limit,
        str(target_id),
    ]
    identity = [
        context["case_version"],
        context["input_revision"],
        context["batch_context_generation"],
    ]
    after = boundary(q.get("cursor"), binding, identity)
    params = dict(
        org=p.organization_id,
        batch=row["batch_id"],
        limit=limit + 1,
        after=after,
        search=search,
    )
    if target_id:
        target = policy.target(
            c, p.organization_id, relation, target_id, for_discovery=True
        )
        ready = policy.scalar(
            c,
            "SELECT app.correction_evidence_ready(:org,:batch,CAST(:docs AS uuid[]))",
            org=p.organization_id,
            batch=row["batch_id"],
            docs=[target["document_id"]],
        )
        if not ready:
            raise AccessDenied(404, "not_found")
        params["doc"] = target["document_id"]
        items = policy.rows(
            c,
            "SELECT id,document_id,field_path,location_kind,record_number,column_name,page,header_name,char_start,char_end,left(text_raw,1024) AS excerpt,(length(text_raw)>1024) AS incomplete FROM app.field_provenance WHERE organization_id=:org AND document_id=:doc AND location_kind<>'derived' AND text_raw IS NOT NULL AND (CAST(:after AS uuid) IS NULL OR id>CAST(:after AS uuid)) ORDER BY id LIMIT :limit",
            **params,
        )
        return page(request, q, context, items, limit, binding, identity)
    table, column = policy.RELATIONS[relation]
    # Literal search over a bounded safe identity expression, never raw email bodies.
    label_keys = {
        "supplier": ["supplier_name", "supplier_id"],
        "po": ["po_number", "supplier_id"],
        "po_line": ["po_line_number", "item_code"],
        "receipt": ["receipt_id", "po_number", "item_code"],
        "email": ["subject_raw", "sender_raw"],
    }[relation]
    expression = (
        "concat_ws(' · '," + ",".join("v." + k + "::text" for k in label_keys) + ")"
    )
    candidates = policy.rows(
        c,
        "SELECT v.id,s.document_id,s.id AS source_record_id,left("
        + expression
        + ",512) AS label FROM app."
        + table
        + " v "
        + joins(relation)
        + " JOIN app.batch_finalization_documents f ON f.organization_id=s.organization_id AND f.document_id=s.document_id WHERE v.organization_id=:org AND f.batch_id=:batch AND f.disposition='included' AND app.correction_evidence_ready(:org,:batch,ARRAY[s.document_id]) AND (CAST(:after AS uuid) IS NULL OR v.id>CAST(:after AS uuid)) AND (:search='' OR strpos(lower("
        + expression
        + "),lower(:search))>0) ORDER BY v.id LIMIT :limit",
        **params,
    )
    items = []
    for item in candidates:
        target = policy.target(
            c, p.organization_id, relation, item["id"], for_discovery=True
        )
        allowed, reason = confirmation(
            c, p.organization_id, row["batch_id"], relation, target, header, line, po
        )
        current = next(
            (
                x
                for x in links
                if x.get(column) == item["id"] and x.get("line_id") == line_id
            ),
            None,
        )
        items.append(
            dict(
                **item,
                can_confirm=allowed and not row["rejected_at"],
                blocked_reason="case_not_editable" if row["rejected_at"] else reason,
                link_id=current["id"] if current else None,
                state=current["state"] if current else None,
            )
        )
    return page(request, q, context, items, limit, binding, identity)
