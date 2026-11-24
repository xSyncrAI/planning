"""Bounded PDF interpretation reads; private snapshots never become responses."""

import re
from types import SimpleNamespace
from urllib.parse import urlencode

from src.authorization import AccessDenied
from src.case_inspection import cursor, encode, get_case, query, url
from src.contracts.business_transport import canonical
from src.contracts.business_v4 import DocumentExtraction, PdfPreparation
from src.pdf_acceptance import effective_fields


def snapshot(row, principal):
    value = row.get("pdf_snapshot")
    if not value:
        raise AccessDenied(404, "not_found")
    prep = PdfPreparation.model_validate_json(canonical(value["preparation"]))
    record = (
        DocumentExtraction.model_validate_json(canonical(value["record"]))
        if value["record"]
        else None
    )
    doc = SimpleNamespace(**{**value["document"], "preparation": prep})
    envelope = SimpleNamespace(
        documents=[doc],
        request=SimpleNamespace(organization_id=principal.organization_id),
        corrections=value["corrections"],
        line_sources=value["line_sources"],
    )
    fields = effective_fields(
        envelope, value["member"], record or SimpleNamespace(fields=[])
    )
    return value, prep, record, fields


def read(request, connection, principal, case):
    limit, params = query(request)
    row = get_case(connection, principal, case)
    value, prep, record, fields = snapshot(row, principal)
    binding = [str(principal.organization_id), str(case), "pdf-extraction"]
    identity = [
        str(row["version"]),
        str(record.id) if record else None,
        value["preparation_fingerprint"],
        value["current"],
        row["processing"],
    ]
    after = cursor(params.get("cursor"), binding, identity)
    offset = 0
    if after is not None:
        if (
            len(after) != 1
            or type(after[0]) is not int
            or not 0 <= after[0] <= len(prep.field_paths)
        ):
            raise AccessDenied(422, "invalid_case_query")
        offset = after[0]
    base = url(principal.organization_id, case, "/extraction")
    source_url = (
        f"/api/v1/organizations/{principal.organization_id}/documents/"
        f"{value['document_id']}/content"
    )
    original = {f.field_path: f for f in record.fields} if record else {}
    region_map = {r.region: r for r in prep.regions}
    calls = record.calls if record else []
    configuration = value["configuration"]["extraction"]
    state = (
        record.state
        if record
        else "unavailable"
        if row["processing"] == "failed"
        else "pending"
    )
    items = []
    for path in prep.field_paths[offset : offset + limit]:
        field = fields[path]
        prior = original.get(path)
        raw = prior.raw if prior else None
        raw_url = (
            base
            + "/fields/"
            + path
            + "?"
            + urlencode(
                dict(
                    version=str(row["version"]),
                    record=str(record.id) if record else "pending",
                )
            )
        )
        line_id = None
        if path.startswith("lines."):
            ordinal = int(path.split(".")[1])
            source_row = next(
                r
                for r in value["document"]["source_rows"]
                if r["technical_ordinal"] == ordinal
            )
            line_id = next(
                b["line_id"]
                for b in value["line_sources"]
                if b["source_row_id"] == source_row["id"]
            )
        citations = []
        for span in prior.spans[:16] if prior else []:
            region = region_map[span.region]
            quote = region.text[span.start : span.end]
            citations.append(
                dict(
                    region=span.region,
                    page=1,
                    bbox=region.bbox,
                    start=span.start,
                    end=span.end,
                    text_preview=quote[:1000],
                    text_complete=len(quote) <= 1000,
                    text_url=raw_url + "&" + urlencode(dict(region=span.region)),
                    content_url=source_url,
                )
            )
        trusted = record is not None and record.state == "completed"

        def public_value(v):
            return v if not isinstance(v, str) or len(v) <= 4096 else None

        items.append(
            dict(
                field_path=path,
                line_id=line_id,
                original_value=public_value(field["original_value"])
                if trusted
                else None,
                value=public_value(field["value"]),
                classification=field["status"]
                if trusted or field["correction_id"]
                else "unknown",
                original_classification=field["original_status"]
                if trusted
                else "unknown",
                method="correction"
                if field["correction_id"]
                else "openai"
                if trusted
                else "unavailable"
                if state != "pending"
                else "pending",
                correction_id=field["correction_id"],
                original_raw_preview=raw[:1000] if raw is not None else None,
                original_raw_complete=raw is None or len(raw) <= 1000,
                original_raw_url=raw_url,
                citations=citations,
                citations_complete=prior is None or len(prior.spans) <= 16,
                citation_count=len(prior.spans) if prior else 0,
            )
        )
    next_offset = offset + limit
    token = (
        encode([1, binding, identity, [next_offset]])
        if next_offset < len(prep.field_paths)
        else None
    )
    return dict(
        organization_id=principal.organization_id,
        case_id=case,
        context=dict(
            input_revision=str(row["input_revision"]),
            case_version=str(row["version"]),
            accepted_result_id=row["accepted_result_id"],
            analysis_current=value["current"],
        ),
        metadata=dict(
            state=state,
            current=value["current"],
            document_id=value["document_id"],
            preparation_id=value["preparation_id"],
            extraction_id=record.id if record else None,
            requested_model=configuration["model"],
            returned_model=calls[-1].returned_model if calls else None,
            prompt_version=configuration["prompt_version"],
            parser_version=prep.parser_version,
            schema_version=configuration["schema_version"],
            recorded_call_count=len(calls),
            input_tokens=sum(c.input_tokens for c in calls)
            if calls and all(c.input_tokens is not None for c in calls)
            else None,
            output_tokens=sum(c.output_tokens for c in calls)
            if calls and all(c.output_tokens is not None for c in calls)
            else None,
            failure_code=record.failure_code if record else value["last_error"],
            content_url=source_url,
        ),
        items=items,
        next_cursor=token,
        next_url=base + "?" + urlencode(dict(limit=limit, cursor=token))
        if token
        else None,
    )


def fragment(request, connection, principal, case, path):
    if not re.fullmatch(r"(header\.[a-z_]+|lines\.[1-5]\.[a-z_]+)", path):
        raise AccessDenied(404, "not_found")
    params = request.query_params
    if any(
        len(params.getlist(k)) != 1
        or k not in {"offset", "region", "version", "record"}
        for k in params
    ) or not re.fullmatch(r"0|[1-9][0-9]{0,9}", params.get("offset", "0")):
        raise AccessDenied(422, "invalid_case_query")
    row = get_case(connection, principal, case)
    _, prep, record, _ = snapshot(row, principal)
    expected_record = str(record.id) if record else "pending"
    if (
        params.get("version") != str(row["version"])
        or params.get("record") != expected_record
    ):
        raise AccessDenied(409, "version_conflict")
    if path not in prep.field_paths:
        raise AccessDenied(404, "not_found")
    field = (
        next((f for f in record.fields if f.field_path == path), None)
        if record
        else None
    )
    text = field.raw or "" if field else ""
    region = params.get("region")
    if region is not None:
        span = (
            next((s for s in field.spans if s.region == region), None)
            if field
            else None
        )
        if span is None:
            raise AccessDenied(404, "not_found")
        prepared = next(r for r in prep.regions if r.region == region)
        text = prepared.text[span.start : span.end]
    offset = int(params.get("offset", "0"))
    if offset > len(text) or offset > 2147483647:
        raise AccessDenied(422, "invalid_case_query")
    next_offset = offset + 4096 if offset + 4096 < len(text) else None
    base = url(principal.organization_id, case, "/extraction/fields/" + path)
    return dict(
        text=text[offset : offset + 4096],
        offset=offset,
        next_offset=next_offset,
        next_url=base
        + "?"
        + urlencode(
            dict(
                version=str(row["version"]),
                record=expected_record,
                **({"region": region} if region else {}),
                offset=next_offset,
            )
        )
        if next_offset is not None
        else None,
        encoding="text",
    )
