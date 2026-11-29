"""Read-only, request-pinned history. Never hydrates files or runs providers."""

# Keep scoped SQL readable as complete clauses.
# ruff: noqa: E501

import json
from datetime import datetime
from functools import wraps
from urllib.parse import urlencode
from uuid import UUID, uuid5

from sqlalchemy import text

from src.authorization import AccessDenied
from src.case_inspection import cursor, encode, get_case, identifier, query
from src.contracts.business_transport import (
    MAX_INPUT,
    MAX_OUTPUT,
    fingerprint,
    runtime_only,
)
from src.history_models import RunEntry

SUPPORTED = {
    "durable-business-v2",
    "durable-business-v3",
    "durable-business-v4",
    "durable-csv-case-result-v1",
}
KINDS = {
    "inputs",
    "lines",
    "evidence",
    "checks",
    "explanation",
    "citations",
    "participations",
    "decisions",
    "versions",
}
HEADER = {
    "invoice_number",
    "supplier_id",
    "supplier_name",
    "remit_to_address",
    "po_number",
    "invoice_date",
    "currency",
    "tax",
    "shipping",
    "discount",
    "invoice_total",
    "classifications",
}
LINE = {
    "line_id",
    "line_number",
    "po_line_number",
    "item_code",
    "quantity",
    "unit",
    "unit_price",
    "line_amount",
    "classifications",
}
LINK = {
    "id",
    "line_id",
    "state",
    "method",
    "supplier_version_id",
    "po_version_id",
    "po_line_version_id",
    "receipt_version_id",
    "email_version_id",
    "relation",
    "target_id",
    "citation_ids",
    "authority_id",
    "provenance_ids",
}


def safe_history(callback):
    @wraps(callback)
    def read(*args, **kwargs):
        try:
            return callback(*args, **kwargs)
        except (KeyError, TypeError, AttributeError, RecursionError):
            unavailable()

    return read


def rows(c, sql, **params):
    return [dict(r) for r in c.execute(text(sql), params).mappings()]


def unavailable():
    raise AccessDenied(503, "dependency_unavailable")


def prefix(p, case):
    return f"/api/v1/organizations/{p.organization_id}/cases/{case}"


def require_capability(c):
    if not c.scalar(
        text(
            "SELECT to_regclass('app.run_acceptances') IS NOT NULL AND to_regprocedure('app.current_run_resolutions(uuid,uuid)') IS NOT NULL"
        )
    ):
        unavailable()


def context(p, row, run=None, acceptance=None):
    value = dict(
        organization_id=p.organization_id,
        case_id=row["id"],
        case_version=str(row["version"]),
        current_accepted_result_id=row["accepted_result_id"],
        current_analysis_fresh=bool(row["accepted_result_id"])
        and not row["accepted_is_stale"]
        and not bool(row["rejected_at"]),
    )
    if run:
        value.update(
            request_id=run["id"],
            result_id=run["result_id"],
            selected_run_is_accepted=run["accepted"],
            availability=run["availability"],
            acceptance_applicability="recorded"
            if acceptance
            else "not_accepted"
            if run["disposition"] != "accepted"
            else "unknown",
        )
    return value


def page(request, ctx, values, binding, identity):
    limit, q = query(request)
    after = cursor(q.get("cursor"), binding, identity)
    offset = 0
    if after is not None:
        if (
            len(after) != 1
            or type(after[0]) is not int
            or not 0 <= after[0] <= len(values)
        ):
            raise AccessDenied(422, "invalid_case_query")
        offset = after[0]
    more = offset + limit < len(values)
    token = encode([1, binding, identity, [offset + limit]]) if more else None
    return dict(
        context=ctx,
        items=values[offset : offset + limit],
        next_cursor=token,
        next_url=request.url.path + "?" + urlencode(dict(limit=limit, cursor=token))
        if token
        else None,
    )


@safe_history
def discovery(request, c, p, case, kind):
    row = get_case(c, p, case)
    require_capability(c)
    limit, q = query(request)
    binding = [str(p.organization_id), str(case), kind]
    identity = [str(row["version"])]
    boundary = cursor(q.get("cursor"), binding, identity)
    params = dict(org=p.organization_id, case=case, limit=limit + 1)
    if kind == "revisions":
        sql = "SELECT r.id,r.revision,r.created_at,r.changed_by AS actor_id,coalesce(s.quality,'unknown') AS membership_quality FROM app.case_revisions r LEFT JOIN app.case_revision_link_sets s ON s.organization_id=r.organization_id AND s.case_id=r.case_id AND s.revision_id=r.id WHERE r.organization_id=:org AND r.case_id=:case"
        order, types = "r.revision,r.id", ("bigint", "uuid")
        high = rows(
            c,
            "SELECT revision AS first,id AS second FROM app.case_revisions WHERE organization_id=:org AND case_id=:case ORDER BY revision DESC,id DESC LIMIT 1",
            org=p.organization_id,
            case=case,
        )
    else:
        sql = "SELECT r.id,r.created_at FROM app.analysis_requests r WHERE r.organization_id=:org AND r.case_id=:case"
        order, types = "r.created_at,r.id", ("timestamptz", "uuid")
        high = rows(
            c,
            "SELECT created_at AS first,id AS second FROM app.analysis_requests WHERE organization_id=:org AND case_id=:case ORDER BY created_at DESC,id DESC LIMIT 1",
            org=p.organization_id,
            case=case,
        )
    highkey = [str(high[0]["first"]), str(high[0]["second"])] if high else None
    lastkey = None
    if boundary is not None:
        try:
            if len(boundary) != 2:
                raise ValueError()
            highkey, lastkey = boundary
            for key in (highkey, lastkey):
                if not isinstance(key, list) or len(key) != 2:
                    raise ValueError()
                identifier(key[1])
                if types[0] == "bigint":
                    if (
                        not isinstance(key[0], str)
                        or not key[0].isascii()
                        or not key[0].isdigit()
                        or not 1 <= int(key[0]) <= 9223372036854775807
                    ):
                        raise ValueError()
                elif datetime.fromisoformat(key[0]).tzinfo is None:
                    raise ValueError()
        except (ValueError, TypeError, AttributeError):
            raise AccessDenied(422, "invalid_case_query") from None
    if highkey:
        sql += f" AND ({order})<=(CAST(:hi0 AS {types[0]}),CAST(:hi1 AS uuid))"
        params.update(hi0=highkey[0], hi1=highkey[1])
    if lastkey:
        sql += f" AND ({order})>(CAST(:lo0 AS {types[0]}),CAST(:lo1 AS uuid))"
        params.update(lo0=lastkey[0], lo1=lastkey[1])
    values = rows(c, sql + f" ORDER BY {order} LIMIT :limit", **params)
    token = None
    if len(values) > limit:
        last = values[limit - 1]
        token = encode(
            [
                1,
                binding,
                identity,
                [
                    highkey,
                    [
                        str(
                            last["revision"]
                            if kind == "revisions"
                            else last["created_at"]
                        ),
                        str(last["id"]),
                    ],
                ],
            ]
        )
    items = []
    for item in values[:limit]:
        if kind == "revisions":
            base = prefix(p, case) + "/revisions/" + str(item["id"])
            item.update(
                revision=str(item["revision"]),
                current_input=item["id"] == row["revision_id"],
                detail_url=base,
                lines_url=base + "/lines",
                evidence_url=base + "/evidence",
            )
        else:
            item = load_run(c, p, row, item["id"])[0]
        items.append(item)
    return dict(
        context=context(p, row),
        items=items,
        next_cursor=token,
        next_url=request.url.path + "?" + urlencode(dict(limit=limit, cursor=token))
        if token
        else None,
    )


def load_run(c, p, row, run):
    values = rows(
        c,
        """SELECT r.id,r.case_revision_id,r.snapshot_analysis_id,r.expected_case_version::text,r.created_at,
      r.input_fingerprint,CASE WHEN octet_length(r.input_payload::text)<=:input_cap THEN r.input_payload END AS input,
      m.submission_id,coalesce(j.state,'pending') AS processing,j.last_error,j.disposition,
      a.id AS result_id,a.disposition AS result_disposition,a.result_fingerprint,
      CASE WHEN octet_length(a.payload::text)<=:output_cap THEN a.payload END AS result,
      
      h.envelope_fingerprint,h.envelope,h.stored_result,h.stored_fingerprint,h.envelope_request,h.stored_request,
      cs.active_request_id,CASE WHEN octet_length(s.composition::text)<=:input_cap THEN s.composition END AS snapshot_context
      FROM app.analysis_requests r LEFT JOIN app.analysis_submission_requests m ON m.organization_id=r.organization_id AND m.request_id=r.id
      LEFT JOIN app.sync_jobs j ON j.organization_id=r.organization_id AND j.request_id=r.id
      LEFT JOIN app.analysis_results a ON a.organization_id=r.organization_id AND a.case_id=r.case_id AND a.request_id=r.id
      JOIN app.cases cs ON cs.organization_id=r.organization_id AND cs.id=r.case_id
      JOIN app.batch_snapshots s ON s.organization_id=r.organization_id AND s.id=(r.input_payload->>'snapshot_id')::uuid
      LEFT JOIN LATERAL app.history_run_source(r.organization_id,r.case_id,r.id) h ON true
      WHERE r.organization_id=:org AND r.case_id=:case AND r.id=:run""",
        org=p.organization_id,
        case=row["id"],
        run=run,
        input_cap=MAX_INPUT * 2,
        output_cap=MAX_OUTPUT * 2,
    )
    if not values:
        raise AccessDenied(404, "not_found")
    data = values[0]
    data["csv_parent"] = None
    if (data.get("envelope") or {}).get("transport_version") == "durable-csv-case-v1":
        data["csv_parent"] = c.scalar(
            text("SELECT app.csv_history_parent(:org,:case,:run)"),
            dict(org=p.organization_id, case=row["id"], run=run),
        )
        if (
            data["csv_parent"] is None
            or fingerprint(data["csv_parent"]) != data["envelope"]["parent_fingerprint"]
        ):
            unavailable()
    inp = data["input"]
    if (
        inp is None
        or fingerprint(inp) != data["input_fingerprint"]
        or data["snapshot_context"] is None
        or fingerprint(data["snapshot_context"]) != inp["context_fingerprint"]
    ):
        unavailable()
    # Immutable producer metadata, not private provider settings.
    public_config = {
        k: v
        for k, v in inp["configuration"].items()
        if k not in {"matching", "extraction"}
    }
    disposition = data["disposition"] or data["result_disposition"]
    available = "not_produced"
    payload = data["result"] or data["stored_result"]
    if (
        data["result_id"] is not None
        and data["result"] is None
        or data["stored_request"] is not None
        and data["stored_result"] is None
        or data["envelope_request"] is not None
        and data["envelope"] is None
    ):
        unavailable()
    if payload is not None:
        if fingerprint(payload) != (
            data["result_fingerprint"]
            if data["result"] is not None
            else data["stored_fingerprint"]
        ):
            unavailable()
        if disposition == "invalid":
            available = "invalid"
        elif payload.get("transport_version") not in SUPPORTED:
            available = "unsupported"
        else:
            if (
                data["envelope"] is None
                or fingerprint(data["envelope"]) != data["envelope_fingerprint"]
            ):
                unavailable()
            expected_transport = (
                "durable-csv-case-v1"
                if payload.get("transport_version") == "durable-csv-case-result-v1"
                else payload.get("transport_version")
            )
            if data["envelope"].get("transport_version") != expected_transport:
                unavailable()
            available = "available"
    raw = dict(
        id=data["id"],
        submission_id=data["submission_id"],
        case_revision_id=data["case_revision_id"],
        input_revision=inp["input_revision"],
        context_generation=inp["context_generation"],
        snapshot_id=inp["snapshot_id"],
        snapshot_analysis_id=data["snapshot_analysis_id"],
        expected_case_version=data["expected_case_version"],
        configuration=public_config,
        created_at=data["created_at"],
        processing=data["processing"],
        disposition=disposition,
        last_error=data["last_error"],
        active=data["active_request_id"] == data["id"],
        accepted=row["accepted_result_id"] == data["result_id"]
        and data["result_id"] is not None,
        analysis_current=row["accepted_result_id"] == data["result_id"]
        and data["result_id"] is not None
        and not row["accepted_is_stale"]
        and not bool(row["rejected_at"]),
        result_id=data["result_id"],
        availability=available,
        detail_url=prefix(p, row["id"]) + "/runs/" + str(run),
    )
    entry = RunEntry.model_validate(raw).model_dump(mode="json")
    data["payload"] = payload
    return entry, data


def selected(request, c, p, case, run):
    row = get_case(c, p, case)
    require_capability(c)
    entry, data = load_run(c, p, row, run)
    acceptance = rows(
        c,
        "SELECT event_id,recorded_at,outcome,evaluator_version,basis_version,complete FROM app.run_acceptances WHERE organization_id=:org AND case_id=:case AND request_id=:run",
        org=p.organization_id,
        case=case,
        run=run,
    )
    ctx = context(p, row, entry, acceptance)
    return row, entry, data, ctx, acceptance


@safe_history
def detail(request, c, p, case, run):
    if request.query_params:
        raise AccessDenied(422, "invalid_case_query")
    row, entry, data, ctx, _ = selected(request, c, p, case, run)
    base = entry["detail_url"]
    value = dict(
        context=ctx,
        run=entry,
        corrections_url=prefix(p, case) + "/corrections",
        decision_receipts_url=prefix(p, case) + "/decisions",
        versions_url=None,
    )
    for kind in (
        "inputs",
        "checks",
        "explanation",
        "citations",
        "participations",
        "decisions",
    ):
        value[kind + "_url"] = base + "/" + kind
    if entry["availability"] == "available":
        key = uuid5(UUID(str(run)), "versions")
        binding = [str(p.organization_id), str(case), str(run), "versions", str(key)]
        token = encode([1, binding, content_identity(row, entry, data), []])
        value["versions_url"] = (
            base + "/values/versions/" + str(key) + "?" + urlencode(dict(cursor=token))
        )
    return value


def validated(data):
    if (
        not data.get("payload")
        or data["payload"].get("transport_version") not in SUPPORTED
    ):
        return None, None
    try:
        from src.sync_mapping import hydrate, validate_result

        source = {"envelope": data["envelope"]}
        if data["envelope"].get("transport_version") == "durable-csv-case-v1":
            source["parent"] = data["csv_parent"]
        envelope = hydrate(source, None)
        result = validate_result(data["payload"], envelope)
        return envelope, result
    except (ValueError, KeyError, TypeError, RecursionError):
        unavailable()


def records(c, p, row, entry, data, kind, acceptance):
    case = str(row["id"])
    run = UUID(entry["id"])
    output = []

    def add(key, value, label=None):
        # Only explicitly selected/validated fields may enter the fragment store.
        runtime_only(value)
        output.append(
            (
                uuid5(run, kind + ":" + str(key)),
                str(label if label is not None else key),
                value,
            )
        )

    if kind == "decisions":
        at = rows(
            c,
            "SELECT decision_id,issue_id,observation_id,applicable,reason FROM app.run_resolution_observations WHERE organization_id=:org AND case_id=:case AND request_id=:run ORDER BY decision_id,issue_id",
            org=p.organization_id,
            case=row["id"],
            run=run,
        )
        now = rows(
            c,
            "SELECT * FROM app.current_run_resolutions(:org,:case)",
            org=p.organization_id,
            case=row["id"],
        )
        indexed = {(str(v["decision_id"]), str(v["issue_id"])): v for v in now}
        for v in at:
            key = (str(v["decision_id"]), str(v["issue_id"]))
            current = indexed.pop(key, None)
            add(
                ":".join(key),
                dict(
                    decision_id=key[0],
                    issue_id=key[1],
                    observation_id=str(v["observation_id"]),
                    at_acceptance=v["applicable"],
                    acceptance_reason=v["reason"],
                    currently_applicable=current["applicable"] if current else False,
                    current_reason=current["reason"]
                    if current
                    else "missing_observation",
                ),
            )
        for key, v in indexed.items():
            add(
                ":".join(key),
                dict(
                    decision_id=key[0],
                    issue_id=key[1],
                    observation_id=str(v["observation_id"]),
                    at_acceptance=False if acceptance else None,
                    acceptance_reason="not_recorded_at_acceptance"
                    if acceptance
                    else "unknown",
                    currently_applicable=v["applicable"],
                    current_reason=v["reason"],
                ),
            )
        return output
    if kind in {"inputs", "lines", "evidence"}:
        inp = data["input"].get("case_input")
        if not isinstance(inp, dict):
            unavailable()
        if kind == "inputs":
            add(
                "submitted",
                dict(
                    layer="submitted",
                    header={
                        k: v for k, v in inp.get("header", {}).items() if k in HEADER
                    },
                ),
                "Submitted input",
            )
        if kind == "lines":
            for line in inp.get("lines", []):
                add(
                    "submitted:" + line["line_id"],
                    dict(
                        layer="submitted",
                        **{k: v for k, v in line.items() if k in LINE},
                    ),
                    line["line_id"],
                )
        if kind == "evidence":
            links = [
                v for v in data["snapshot_context"]["links"] if v["case_id"] == case
            ]
            for i, link in enumerate(links):
                add(
                    str(i),
                    {k: v for k, v in link.items() if k in LINK},
                    link.get("id", str(i)),
                )
        if (
            entry["availability"] == "available"
            and data["payload"].get("transport_version") == "durable-business-v4"
            and kind != "evidence"
        ):
            env, result = validated(data)
            from src.pdf_acceptance import effective_member, source

            member = next(m for m in env.context.registry if m["case_id"] == case)
            document = source(env, member)
            record = next(
                (
                    r
                    for r in result.extractions
                    if document is not None and r.document_id == document.document_id
                ),
                None,
            )
            if record is not None:
                effective = effective_member(env, member, record)
                if kind == "inputs":
                    add(
                        "effective",
                        dict(
                            layer="run_effective",
                            header={
                                k: v
                                for k, v in effective["header"].items()
                                if k in HEADER
                            },
                            interpretation_id=str(record.id),
                        ),
                        "Run effective interpretation",
                    )
                    # Bounded record fragments preserve original extraction authority.
                    add(
                        "extraction",
                        record.model_dump(mode="json"),
                        "Original retained extraction",
                    )
                else:
                    for line in effective["lines"]:
                        add(
                            "effective:" + line["line_id"],
                            dict(
                                layer="run_effective",
                                **{k: v for k, v in line.items() if k in LINE},
                            ),
                            line["line_id"],
                        )
        return output
    if entry["availability"] != "available":
        return []
    env, result = validated(data)
    payload = result.model_dump(mode="json")
    relevant = [
        v
        for v in payload["checks"]
        if any(pt["case_id"] == case for pt in v["participants"])
    ]
    if kind == "checks":
        for v in relevant:
            add(v["id"], v, v["check_type"])
    elif kind == "participations":
        for v in relevant:
            for i, pt in enumerate(v["participants"]):
                add(
                    v["id"] + ":" + str(i),
                    dict(check_id=v["id"], scope=v["scope"], **pt),
                    v["check_type"],
                )
    elif kind == "explanation":
        ids = set(payload["case_findings"].get(case, []))
        for v in payload["explanations"]:
            if v["check_id"] in ids:
                add(v["check_id"], v, "Explanation")
        for i, v in enumerate(payload["notices"]):
            if v.get("case_id") in (case, None):
                add("notice:" + str(i), v, "Notice")
    elif kind == "citations":
        nodes = {v["id"]: v for v in payload["provenance"]}
        needed = set(pid for v in relevant for pid in v["provenance_ids"])
        pending = list(needed)
        while pending:
            key = pending.pop()
            if key not in nodes:
                unavailable()
            for parent in nodes[key]["parents"]:
                if parent not in needed:
                    needed.add(parent)
                    pending.append(parent)
        for key in sorted(needed):
            node = dict(nodes[key])
            if node.get("citation"):
                doc = node["citation"]["document_id"]
                node["source_url"] = (
                    f"/api/v1/organizations/{p.organization_id}/documents/{doc}/content"
                )
            add(key, node, key)
    elif kind == "versions":
        # This identity is stable and discoverable from run detail.
        versions = dict(policy=payload["versions"])
        versions.update(
            {
                k: payload.get(k)
                for k in (
                    "transport_version",
                    "mapping_version",
                    "schema_version",
                    "graph_version",
                    "model_version",
                    "prompt_version",
                )
            }
        )
        versions["provider_configuration"] = {
            section: {
                k: v
                for k, v in data["input"]["configuration"].get(section, {}).items()
                if k
                in {
                    "mode",
                    "model",
                    "parser_version",
                    "prompt_version",
                    "tool_version",
                    "schema_version",
                }
            }
            for section in ("matching", "extraction")
        }
        runtime_only(versions)
        output.append((uuid5(run, "versions"), "Recorded versions", versions))
    return output


def serialized(value):
    return json.dumps(
        value,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
        default=str,
        allow_nan=False,
    )


def content_identity(row, entry, data):
    return [
        entry["id"],
        entry["result_id"],
        data["input_fingerprint"],
        data["result_fingerprint"] or data["stored_fingerprint"],
        entry["availability"],
        str(row["version"]),
        str(row["accepted_result_id"]),
        bool(row["accepted_is_stale"]),
        bool(row["rejected_at"]),
    ]


@safe_history
def collection(request, c, p, case, run, kind, *, fragment=None):
    row, entry, data, ctx, acceptance = selected(request, c, p, case, run)
    if kind not in KINDS:
        raise AccessDenied(422, "invalid_case_query")
    values = records(c, p, row, entry, data, kind, acceptance)
    base = entry["detail_url"]
    identity = content_identity(row, entry, data)
    binding = [str(p.organization_id), str(case), str(run), kind]
    if fragment is not None:
        # Fragments must bind content/availability AND current applicability state.
        params = dict(request.query_params)
        if (
            len(params) != len(request.query_params.multi_items())
            or set(params) - {"offset", "cursor"}
            or not params.get("cursor")
            or len(params["cursor"]) > 4096
        ):
            raise AccessDenied(422, "invalid_case_query")
        cursor(params["cursor"], binding + [str(fragment)], identity)
        raw_offset = params.get("offset", "0")
        if (
            not raw_offset.isascii()
            or not raw_offset.isdigit()
            or not 0 <= int(raw_offset) <= 2147483647
        ):
            raise AccessDenied(422, "invalid_case_query")
        found = next((v for v in values if v[0] == fragment), None)
        if found is None:
            raise AccessDenied(404, "not_found")
        value = serialized(found[2])
        offset = int(raw_offset)
        if offset > len(value):
            raise AccessDenied(422, "invalid_case_query")
        following = offset + 4096 if offset + 4096 < len(value) else None
        return dict(
            context=ctx,
            text=value[offset : offset + 4096],
            offset=offset,
            next_offset=following,
            next_url=request.url.path
            + "?"
            + urlencode(dict(offset=following, cursor=params["cursor"]))
            if following is not None
            else None,
            encoding="json",
        )
    items = []
    for key, label, value in values:
        raw = serialized(value)
        token = encode([1, binding + [str(key)], identity, []])
        item = dict(
            id=key,
            kind=kind,
            label=label[:256],
            value_preview=raw[:1024],
            incomplete=len(raw) > 1024,
            value_url=base + f"/values/{kind}/{key}?" + urlencode(dict(cursor=token)),
        )
        if kind == "checks":
            item.update(
                check_type=value["check_type"],
                execution_state=value["execution_state"],
                result=value["result"],
            )
        if kind == "decisions":
            item.update(
                {
                    k: value[k]
                    for k in (
                        "decision_id",
                        "at_acceptance",
                        "currently_applicable",
                        "acceptance_reason",
                        "current_reason",
                    )
                }
            )
            item["receipt_url"] = prefix(p, case) + "/decisions/" + value["decision_id"]
        items.append(item)
    return page(request, ctx, items, binding, identity)
