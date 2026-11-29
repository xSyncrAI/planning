"""Bounded advisory projection; never expose prompts, calls or tool transcripts."""

from urllib.parse import urlencode

from sqlalchemy import text

from src.authorization import AccessDenied
from src.case_inspection import cursor, encode, get_case, query, url

HYPOTHESES = {
    "possible_supplier_alias": "Model hypothesis: possible supplier alias.",
    "possible_po_reference": "Model hypothesis: possible purchase-order reference.",
    "possible_line_description": "Model hypothesis: possible line correspondence.",
    "insufficient_evidence": "Insufficient evidence to recommend a match.",
}


def assistance(request, c, p, case):
    limit, parameters = query(request)
    if limit > 25:
        raise AccessDenied(422, "invalid_case_query")
    row = get_case(c, p, case)
    binding = [str(p.organization_id), str(case), "matching"]
    identity = [str(row["accepted_result_id"]), str(row["version"])]
    after = cursor(parameters.get("cursor"), binding, identity)
    if after is not None and (
        len(after) != 1 or type(after[0]) is not int or after[0] < 0 or after[0] > 1000
    ):
        raise AccessDenied(422, "invalid_case_query")
    offset = after[0] if after else 0
    params = dict(
        org=p.organization_id,
        case=case,
        result=row["accepted_result_id"],
        offset=offset,
        limit=limit + 1,
    )
    metadata = (
        c.execute(
            text(
                "SELECT payload-'decisions' AS metadata "
                "FROM app.matching_recommendations "
                "WHERE organization_id=:org AND case_id=:case AND result_id=:result"
            ),
            params,
        )
        .mappings()
        .one_or_none()
    )
    meta = metadata["metadata"] if metadata else {}
    if not metadata and row.get("graph_version") in {
        "business-pipeline-v2",
        "csv-batch-pipeline-v1",
    }:
        raise AccessDenied(503, "dependency_unavailable")
    decisions = (
        c.execute(
            text("""SELECT d FROM app.matching_recommendations m,
jsonb_array_elements(m.payload->'decisions') WITH ORDINALITY e(d,n)
WHERE organization_id=:org AND case_id=:case AND result_id=:result
ORDER BY n OFFSET :offset LIMIT :limit"""),
            params,
        )
        .scalars()
        .all()
    )
    items = []
    for decision in decisions[:limit]:
        references = []
        for citation in decision["evidence"]:
            references.append(
                dict(
                    document_id=citation["document_id"],
                    source_record_id=citation["source_record_id"],
                    location=citation["location"],
                    excerpt=citation["text_raw"][:512],
                    incomplete=len(citation["text_raw"]) > 512,
                    content_url=f"/api/v1/organizations/{p.organization_id}/documents/{citation['document_id']}/content",
                )
            )
        items.append(
            dict(
                relation=decision["relation"],
                source=decision["source"],
                target_id=decision["target_id"],
                disposition=decision["disposition"],
                hypothesis=HYPOTHESES[decision["hypothesis"]],
                uncertainty=decision["uncertainty"],
                references=references,
            )
        )
    next_cursor = (
        encode([1, binding, identity, [offset + limit]])
        if len(decisions) > limit
        else None
    )
    return dict(
        organization_id=p.organization_id,
        case_id=case,
        analysis_id=row["accepted_result_id"],
        current=bool(row["accepted_result_id"]) and not row["accepted_is_stale"],
        state=meta.get("state", "disabled"),
        failure_code=meta.get("failure_code"),
        requested_model=meta.get("requested_model"),
        returned_model=meta.get("returned_model"),
        prompt_version=meta.get("prompt_version"),
        tool_version=meta.get("tool_version"),
        call_count=meta.get("call_count", 0),
        items=items,
        next_cursor=next_cursor,
        next_url=url(p.organization_id, case, "/matching-assistance")
        + "?"
        + urlencode(dict(limit=limit, cursor=next_cursor))
        if next_cursor
        else None,
    )
