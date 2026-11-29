"""Application-local advisory acceptance from frozen sources, never graph imports."""

import json
from collections import defaultdict
from decimal import Decimal

from src.contracts.business_transport import canonical, fingerprint
from src.structured_evidence import SCHEMAS, STRUCTURAL, records

SOURCE_FIELDS = {
    "supplier_id",
    "supplier_name",
    "remit_to_address",
    "po_number",
    "po_line_number",
    "item_code",
}
LOCATION_FIELDS = (
    "kind",
    "record",
    "column",
    "page",
    "region",
    "part",
    "header_name",
    "start",
    "end",
)


def citation(document, row, ref):
    return dict(
        document_id=str(document.document_id),
        occurrence_id=str(document.occurrence_id),
        source_record_id=row,
        content_hash=document.content_hash,
        location={k: ref["location"].get(k) for k in LOCATION_FIELDS},
        text_raw=ref["text_raw"],
    )


def cite_key(c):
    value = c.model_dump(mode="json") if hasattr(c, "model_dump") else dict(c)
    value["location"] = {k: v for k, v in value["location"].items() if v is not None}
    return fingerprint(value)


def same_value(name, left, right):
    if left is None or right is None:
        return left is right
    if name in {
        "po_line_number",
        "ordered_quantity",
        "unit_price",
        "receipt_line_id",
        "received_quantity",
    }:
        return Decimal(str(left)) == Decimal(str(right))
    return str(left) == str(right)


def reference_view(envelope):
    grouped = defaultdict(list)
    source_rows = {}
    source_citations = {}
    for document in envelope.documents:
        indices = {r["record_number"]: r for r in document.source_rows}
        for parsed in records(document.content.encode(), document.profile):
            if parsed["type"] != "row":
                continue
            row = indices.get(parsed["record"])
            if row is None:
                raise ValueError("matching_missing_source_row")
            citations = [
                citation(document, row["id"], ref) for ref in parsed["references"]
            ]
            source_rows[row["id"]] = parsed
            source_citations[row["id"]] = citations
            kind = parsed["kind"]
            if kind not in {"supplier", "po"}:
                continue
            bound = [
                r
                for r in envelope.context.reference_records
                if (
                    kind == "supplier"
                    and r.get("source_record_id") == row["source_record_id"]
                    and "supplier_name" in r
                )
                or (kind == "po" and r.get("source_row_id") == row["id"])
            ]
            if len(bound) != 1:
                raise ValueError("matching_reference_binding")
            values = parsed["values"]
            if any(
                k in bound[0] and not same_value(k, bound[0][k], v)
                for k, v in values.items()
            ):
                raise ValueError("matching_reference_values")
            key = (
                (str(values.get("supplier_id")),)
                if kind == "supplier"
                else (str(values.get("po_number")), str(values.get("po_line_number")))
            )
            grouped[kind, key].append((bound[0], parsed, citations, row["id"]))
    refs = []
    for (kind, key), members in sorted(grouped.items()):
        members = sorted(members, key=lambda x: x[3])
        semantics = {
            canonical(
                {
                    k: [
                        p["classifications"][k],
                        p["values"][k]
                        if p["classifications"][k] in {"present", "unsupported"}
                        else p["fields"][k],
                    ]
                    for k in SCHEMAS[kind]
                }
            )
            for _, p, _, _ in members
        }
        usable = len(semantics) == 1 and all(
            all(
                p["classifications"][k] in {"present", "unsupported"}
                for k in STRUCTURAL[kind]
            )
            and not any(f["category"] == "structure" for f in p["findings"])
            for _, p, _, _ in members
        )
        unique = {cite_key(c): c for _, _, cs, _ in members for c in cs}
        refs.append(
            dict(
                id=min(r["id"] for r, _, _, _ in members),
                kind=kind,
                key=key,
                values=members[0][1]["values"],
                citations=unique,
                usable=usable,
                version=members[0][0].get("po_version_id"),
            )
        )
    suppliers = {
        r["values"]["supplier_id"]
        for r in refs
        if r["kind"] == "supplier" and r["usable"]
    }
    headers = defaultdict(set)
    for ref in refs:
        if ref["kind"] == "po":
            headers[ref["values"]["po_number"]].add(
                canonical({k: ref["values"][k] for k in SCHEMAS["po"][:4]})
            )
    for ref in refs:
        if ref["kind"] == "po" and (
            ref["values"]["supplier_id"] not in suppliers
            or len(headers[ref["values"]["po_number"]]) != 1
        ):
            ref["usable"] = False
    return refs, source_rows, source_citations


def allowed_relations(envelope, member, refs):
    header = member["header"]
    case = member["case_id"]
    suppliers = [r for r in refs if r["kind"] == "supplier"]
    pos = [r for r in refs if r["kind"] == "po"]
    links = [
        link
        for link in envelope.context.links
        if link["case_id"] == case
        and link["state"] == "confirmed"
        and link.get("confirmed_by")
    ]
    supplier = [
        r
        for r in suppliers
        if r["usable"] and r["values"]["supplier_id"] == header.get("supplier_id")
    ]
    forced = next((link for link in links if link.get("supplier_version_id")), None)
    if forced:
        supplier = [
            r
            for r in suppliers
            if r["id"] == forced["supplier_version_id"] and r["usable"]
        ]
    chosen = supplier[0] if len(supplier) == 1 else None
    po_rows = [
        r
        for r in pos
        if chosen
        and r["values"]["supplier_id"] == chosen["values"]["supplier_id"]
        and r["values"]["po_number"] == header.get("po_number")
    ]
    po = (
        next(iter(sorted(po_rows, key=lambda r: r["key"])), None)
        if po_rows and all(r["usable"] for r in po_rows)
        else None
    )
    forced = next((link for link in links if link.get("po_version_id")), None)
    if forced:
        matches = [
            r for r in pos if r["version"] == forced["po_version_id"] and r["usable"]
        ]
        po = min(matches, key=lambda r: r["id"]) if matches else None
    relations = {}
    if chosen is None:
        relations["supplier", "invoice"] = {
            r["id"]: r for r in suppliers if r["usable"]
        }
    if po is None:
        relations["po", "invoice"] = {r["id"]: r for r in pos if r["usable"]}
    row_map = {
        m["line_id"]: m["source_row_id"]
        for m in envelope.line_sources
        if m["case_id"] == case
    }
    for line in member["lines"]:
        source = "records." + row_map[line["line_id"]]
        if any(
            link.get("po_line_version_id") and link.get("line_id") == line["line_id"]
            for link in links
        ):
            continue
        classes = line.get("classifications", {})
        item = line.get("item_code")
        valid_item = item is not None and classes.get("item_code") in {
            "present",
            "valid",
        }
        number = line.get("po_line_number")
        eligible = [
            r
            for r in pos
            if po
            and r["values"]["po_number"] == po["values"]["po_number"]
            and r["usable"]
        ]
        exact = [
            r
            for r in eligible
            if item is not None
            and r["values"]["item_code"] == item
            and (
                (
                    number is not None
                    and same_value(
                        "po_line_number", r["values"]["po_line_number"], number
                    )
                )
                or (number is None and valid_item)
            )
        ]
        if len(exact) == 1:
            continue
        pool = pos
        if chosen:
            pool = [
                r
                for r in pool
                if r["values"]["supplier_id"] == chosen["values"]["supplier_id"]
            ]
            if valid_item:
                pool = [
                    r
                    for r in pool
                    if r["values"]["item_code"] == item
                    and (
                        po is None
                        or r["values"]["po_number"] == po["values"]["po_number"]
                    )
                ]
        relations["po_line", source] = {r["id"]: r for r in pool if r["usable"]}
    return relations


def verify_label_record(response, source, seen_evidence):
    labels = {f"S{n}": key for n, key in enumerate(sorted(source), 1)}
    used = set(labels.values())
    count = 0
    for evidence in seen_evidence:
        for key in sorted(evidence):
            if key not in used:
                count += 1
                labels[f"C{count}"] = key
                used.add(key)
    if response.get("citation_labels") != labels:
        raise ValueError("matching_label_identity_mismatch")
    supplied = json.loads(canonical(response["provider_output"]))
    for item in supplied:
        if item.get("type") == "message":
            content = item["content"]
            if len(content) != 1 or content[0].get("type") != "output_text":
                raise ValueError("matching_label_output_mismatch")
            final = json.loads(content[0]["text"])
            for decision in final["decisions"]:
                ids = decision["citation_ids"]
                if len(ids) != len(set(ids)) or any(k not in labels for k in ids):
                    raise ValueError("matching_foreign_citation_label")
                decision["citation_ids"] = [labels[k] for k in ids]
            content[0]["text"] = canonical(final)
    if supplied != response["output"]:
        raise ValueError("matching_label_output_mismatch")


def validate_investigations(result, envelope):
    refs, rows, citations = reference_view(envelope)
    members = {m["case_id"]: m for m in envelope.context.registry}
    cfg = envelope.request.configuration.matching
    for record in result.investigations:
        case = str(record.case_id)
        member = members[case]
        if (
            record.input_revision != member["input_revision"]
            or record.context_fingerprint != envelope.request.context_fingerprint
            or record.configuration_fingerprint != fingerprint(cfg)
        ):
            raise ValueError("matching_stale_or_foreign_record")
        relations = allowed_relations(envelope, member, refs)
        source_row_ids = {
            m["source_row_id"] for m in envelope.line_sources if m["case_id"] == case
        }
        source = {
            cite_key(c): c
            for row in source_row_ids
            for c in citations[row]
            if c["location"].get("column") in SOURCE_FIELDS
        }
        if record.state == "not_needed" and relations:
            raise ValueError("matching_false_not_needed")
        if record.state == "disabled" and cfg.mode != "deterministic":
            raise ValueError("matching_mode_downgrade")
        inspected = set()
        for tool in record.tools:
            key = tool.arguments.relation, tool.arguments.source_id
            if key not in relations:
                raise ValueError("matching_foreign_tool_relation")
            pool = relations[key]
            value = json.loads(tool.result_json)
            if tool.name == "list_match_candidates":
                if value != {"candidate_ids": sorted(pool)}:
                    raise ValueError("matching_changed_candidate_set")
            else:
                target = str(tool.arguments.candidate_id)
                if (
                    target not in pool
                    or set(value) != {"candidate_id", "values", "evidence"}
                    or value["candidate_id"] != target
                    or value["values"] != pool[target]["values"]
                ):
                    raise ValueError("matching_candidate_evidence_mismatch")
                supplied = {cite_key(c): c for c in value["evidence"].values()}
                if set(supplied) != set(pool[target]["citations"]):
                    raise ValueError("matching_forged_tool_citation")
                inspected.add((key, target))
        if record.state in {"suggested", "abstained"} and {
            (d.relation, d.source) for d in record.decisions
        } != set(relations):
            raise ValueError("matching_incomplete_relation_coverage")
        for decision in record.decisions:
            key = decision.relation, decision.source
            if key not in relations:
                raise ValueError("matching_foreign_source")
            pool = relations[key]
            cited = {cite_key(c) for c in decision.evidence}
            if decision.target_id is None:
                permitted = set(source) | {
                    k for r in pool.values() for k in r["citations"]
                }
            else:
                target = str(decision.target_id)
                if target not in pool or (key, target) not in inspected:
                    raise ValueError("matching_foreign_or_uninspected_target")
                target_citations = set(pool[target]["citations"])
                columns = {
                    "supplier": {"supplier_name", "remit_to_address"},
                    "po": {"po_number", "supplier_id"},
                    "po_line": {"item_code", "po_line_number", "description"},
                }[decision.relation]
                meaningful = {
                    cite_key(c)
                    for c in decision.evidence
                    if c.text_raw.strip() and c.location.get("column") in columns
                }
                if not meaningful & target_citations or not meaningful & set(source):
                    raise ValueError("matching_missing_source_support")
                permitted = set(source) | target_citations
            if not cited <= permitted:
                raise ValueError("matching_forged_recommendation_citation")
        # Nonparticipating records have no provider transcript to replay. Their
        # source, relation, configuration and recommendation checks above still
        # run; avoid rebuilding the entire reference citation index per case.
        if not record.calls:
            continue
        full_reference_ids = {
            cite_key(c): fingerprint(c)
            for ref in refs
            for c in ref["citations"].values()
        }
        seen_evidence = []
        tool_by_id = {t.call_id: t for t in record.tools}
        for call in record.calls:
            if call.requested_model != cfg.model:
                raise ValueError("matching_model_mismatch")
            if call.response_json is not None:
                response = json.loads(call.response_json)
                if (
                    response.get("model") != call.returned_model
                    or response.get("input_tokens") != call.input_tokens
                    or response.get("output_tokens") != call.output_tokens
                ):
                    raise ValueError("matching_call_metadata_mismatch")
                if (
                    cfg.prompt_version == "matching-prompt-v2"
                    and call.outcome == "completed"
                ):
                    verify_label_record(
                        response,
                        {
                            fingerprint(c)
                            for c in source.values()
                            if c["text_raw"].strip()
                        },
                        seen_evidence,
                    )
                    for item in response["output"]:
                        observation = tool_by_id.get(item.get("call_id"))
                        if observation:
                            evidence = json.loads(observation.result_json).get(
                                "evidence", {}
                            )
                            seen_evidence.append(
                                {
                                    full_reference_ids[cite_key(c)]
                                    for c in evidence.values()
                                }
                            )
        if record.state in {"suggested", "abstained"}:
            response = json.loads(record.calls[-1].response_json)
            output = response.get("output")
            if (
                not isinstance(output, list)
                or len(output) != 1
                or output[0].get("type") != "message"
            ):
                raise ValueError("matching_recorded_final_missing")
            content = output[0].get("content")
            if (
                not isinstance(content, list)
                or len(content) != 1
                or content[0].get("type") != "output_text"
            ):
                raise ValueError("matching_recorded_final_missing")
            final = json.loads(content[0]["text"])
            if set(final) != {"decisions"} or len(final["decisions"]) != len(
                record.decisions
            ):
                raise ValueError("matching_recorded_final_scope")
            known = {fingerprint(c): cite_key(c) for c in source.values()}
            known.update(
                {
                    fingerprint(c): cite_key(c)
                    for ref in refs
                    for c in ref["citations"].values()
                }
            )
            fields = {
                "relation",
                "source",
                "target_id",
                "disposition",
                "hypothesis",
                "uncertainty",
            }
            for supplied, accepted in zip(
                final["decisions"], record.decisions, strict=True
            ):
                if set(supplied) != fields | {"citation_ids"}:
                    raise ValueError("matching_recorded_final_schema")
                data = accepted.model_dump(mode="json")
                if any(data[k] != supplied[k] for k in fields) or [
                    known.get(k) for k in supplied["citation_ids"]
                ] != [cite_key(c) for c in accepted.evidence]:
                    raise ValueError("matching_recorded_conclusion_mismatch")
    return result
