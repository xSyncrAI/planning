"""Bounded accepted explanation reads under existing case authorization."""

import json
from urllib.parse import urlencode

from sqlalchemy import text

from src.authorization import AccessDenied
from src.case_inspection import encode, get_case, query, url


def explanation(request, c, p, case):
    limit, parameters = query(request)
    cursor = parameters.get("cursor")
    row = get_case(c, p, case)
    offset = 0
    binding = [str(row["accepted_result_id"]), str(row["version"])]
    if cursor:
        import base64

        try:
            token = json.loads(base64.urlsafe_b64decode(cursor))
            if token[:2] != [1, binding] or type(token[2]) is not int or token[2] < 0:
                raise ValueError
            offset = token[2]
        except (ValueError, TypeError, IndexError, UnicodeError):
            raise AccessDenied(409, "version_conflict") from None
    params = dict(
        org=p.organization_id,
        result=row["accepted_result_id"],
        case=case,
        start=offset,
        count=limit + 1,
    )
    findings = (
        c.execute(
            text("""
      SELECT f->>'check_id' AS id,left(f->>'sentence',4096) AS sentence,
      length(f->>'sentence')>4096 AS incomplete,
      ck.check_type AS check_type,ck.result AS result,
      (SELECT CASE WHEN io.scope_content->>'issue_category'
      IN ('business','input','unsupported') THEN io.scope_content->>'issue_category'
      ELSE i.category END FROM app.issue_observations io JOIN app.issues i
      ON i.id=io.issue_id AND i.organization_id=io.organization_id
      WHERE io.check_result_id=ck.id AND io.organization_id=ck.organization_id
      LIMIT 1) AS issue_category,
      ck.compared_values AS compared,CASE WHEN ck.scope='po_line_projection'
      THEN 'po_line' ELSE ck.scope END AS scope
      FROM app.business_explanations e,
      jsonb_array_elements(e.payload->'findings') WITH ORDINALITY findings(f,ordinal),
      app.check_results ck
      WHERE e.organization_id=:org AND e.case_id=:case AND e.result_id=:result
      AND ck.canonical_check_id=(f->>'check_id')::uuid
      AND ck.organization_id=e.organization_id AND ck.result_id=e.result_id
      AND e.payload->'case_findings' ? (f->>'check_id')
      ORDER BY ordinal OFFSET :start LIMIT :count
    """),
            params,
        )
        .mappings()
        .all()
    )
    items = []
    for finding in findings[:limit]:
        item = dict(finding)
        item["sentence_url"] = url(
            p.organization_id, case, "/values/explanations/" + item["id"]
        )
        item["citations_url"] = url(p.organization_id, case, "/citations")
        items.append(item)
    token = encode([1, binding, offset + limit]) if len(findings) > limit else None
    return dict(
        organization_id=p.organization_id,
        case_id=case,
        analysis_id=row["accepted_result_id"],
        current=bool(row["accepted_result_id"]) and not row["accepted_is_stale"],
        renderer_version="check-sentences-v1" if items else None,
        items=items,
        next_cursor=token,
        next_url=url(p.organization_id, case, "/explanation")
        + "?"
        + urlencode(dict(limit=limit, cursor=token))
        if token
        else None,
    )
