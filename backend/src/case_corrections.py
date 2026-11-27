"""Transactional owner corrections; immutable evidence and shared invalidation."""

# SQL clauses are kept intact for review.
# ruff: noqa: E501

import hashlib
import json
from decimal import Decimal
from uuid import UUID

from fastapi.encoders import jsonable_encoder
from sqlalchemy import text

from src.authorization import AccessDenied
from src.correction_models import HEADER_FIELDS, LINE_FIELDS

RELATIONS = {
    "supplier": ("supplier_versions", "supplier_version_id"),
    "po": ("purchase_order_versions", "po_version_id"),
    "po_line": ("purchase_order_line_versions", "po_line_version_id"),
    "receipt": ("receipt_line_versions", "receipt_version_id"),
    "email": ("email_versions", "email_version_id"),
}
LINK_COLUMNS = [v[1] for v in RELATIONS.values()]


def rows(c, sql, **params):
    return [dict(r) for r in c.execute(text(sql), params).mappings()]


def scalar(c, sql, **params):
    return c.scalar(text(sql), params)


def invalid():
    raise AccessDenied(422, "validation_error")


def owner(p):
    if p.role != "owner":
        raise AccessDenied(403, "forbidden")


def checked(result):
    if "error" in result:
        code = result["error"]
        raise AccessDenied(404 if code == "not_found" else 409, code)
    return result


def fingerprint(command):
    return hashlib.sha256(
        json.dumps(
            command.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
        ).encode()
    ).hexdigest()


def effective_links(c, org, case, revision):
    sets = rows(
        c,
        "SELECT quality FROM app.case_revision_link_sets WHERE organization_id=:org AND case_id=:case AND revision_id=:rev",
        org=org,
        case=case,
        rev=revision,
    )
    if not sets:
        # Explicit fixture/new producers must publish membership. No GET adoption.
        raise AccessDenied(503, "dependency_unavailable")
    if sets[0]["quality"] == "unknown":
        raise AccessDenied(409, "case_not_editable")
    return rows(
        c,
        "SELECT e.* FROM app.evidence_links e JOIN app.case_revision_evidence_links m ON m.organization_id=e.organization_id AND m.link_id=e.id WHERE m.organization_id=:org AND m.case_id=:case AND m.revision_id=:rev ORDER BY e.id",
        org=org,
        case=case,
        rev=revision,
    )


def citations(c, org, batch, identities):
    ids = sorted(set(identities), key=str)
    found = rows(
        c,
        "SELECT p.id,p.document_id FROM app.field_provenance p WHERE p.organization_id=:org AND p.id=ANY(CAST(:ids AS uuid[])) AND p.document_id IS NOT NULL AND p.location_kind<>'derived'",
        org=org,
        ids=ids,
    )
    if len(found) != len(ids):
        invalid()
    docs = {r["document_id"] for r in found}
    if not scalar(
        c,
        "SELECT app.correction_evidence_ready(:org,:batch,CAST(:docs AS uuid[]))",
        org=org,
        batch=batch,
        docs=sorted(docs, key=str),
    ):
        invalid()
    return docs


def csv_field_sources(
    c, org, case, revision, field, line, *, identities=None, limit=101
):
    """Original CSV cells for this invoice field and, when set, this stable line."""
    allowed = HEADER_FIELDS if line is None else LINE_FIELDS
    if field not in allowed:
        invalid()
    return rows(
        c,
        """SELECT p.id,p.document_id,p.record_number,
                  left(p.text_raw,1024) AS value,
                  length(p.text_raw)>1024 AS truncated
           FROM app.cases x
           JOIN app.source_records d ON d.organization_id=x.organization_id
                AND d.id=x.source_record_id AND d.record_kind='invoice'
           JOIN app.source_rows s ON s.organization_id=d.organization_id
                AND s.source_record_id=d.id
           JOIN app.field_provenance p ON p.organization_id=s.organization_id
                AND p.source_row_id=s.id AND p.document_id=d.document_id
                AND p.record_number=s.record_number
           WHERE x.organization_id=:org AND x.id=:case
             AND p.location_kind='csv'
             AND (
                p.normalization_reference_id IS NOT NULL
                OR (CAST(:ids AS uuid[]) IS NOT NULL AND EXISTS (
                    SELECT 1 FROM app.case_revisions r
                    WHERE r.organization_id=x.organization_id AND r.case_id=x.id
                      AND r.id=p.case_revision_id
                ))
             )
             AND p.field_path=:field AND p.column_name=:field AND p.text_raw IS NOT NULL
             AND (CAST(:ids AS uuid[]) IS NULL OR p.id=ANY(CAST(:ids AS uuid[])))
             AND (CAST(:line AS uuid) IS NULL OR EXISTS (
                SELECT 1 FROM app.case_lines l
                JOIN app.case_line_revisions v ON v.organization_id=l.organization_id
                     AND v.case_id=l.case_id AND v.line_id=l.id
                WHERE l.organization_id=x.organization_id AND l.case_id=x.id
                  AND l.id=:line AND l.source_row_id=s.id AND v.case_revision_id=:revision
             ))
           ORDER BY s.record_number,p.id LIMIT :limit""",
        org=org,
        case=case,
        revision=revision,
        field=field,
        line=line,
        ids=identities,
        limit=limit,
    )


def field_sources(c, org, case, revision, field, line, *, identities=None, limit=101):
    original = csv_field_sources(
        c, org, case, revision, field, line, identities=identities, limit=limit
    )
    if original or not scalar(
        c,
        "SELECT to_regprocedure('app.seed_pdf_case_provenance(uuid,uuid,uuid,uuid)') IS NOT NULL",
    ):
        return original
    return rows(
        c,
        """SELECT p.id,p.document_id,NULL::integer AS record_number,
                  left(p.text_raw,1024) AS value,length(p.text_raw)>1024 AS truncated,
                  'pdf' AS location_kind,p.page,
                  CASE p.method WHEN 'pdf_document_anchor' THEN 'document_anchor'
                       ELSE 'prepared_region' END AS purpose
           FROM app.cases x
           JOIN app.pdf_preparations prep ON prep.organization_id=x.organization_id
                AND prep.source_record_id=x.source_record_id
           JOIN app.field_provenance p ON p.organization_id=x.organization_id
                AND p.document_id=prep.document_id
           JOIN app.case_revisions origin ON origin.organization_id=x.organization_id
                AND origin.case_id=x.id AND origin.id=p.case_revision_id
           LEFT JOIN app.case_line_revisions source_line
                ON source_line.organization_id=p.organization_id
                AND source_line.id=p.line_revision_id
           WHERE x.organization_id=:org AND x.id=:case
                AND p.method IN ('pdf_prepared_region','pdf_document_anchor')
                AND p.location_kind='pdf' AND p.field_path=:field
                AND (CAST(:ids AS uuid[]) IS NULL OR p.id=ANY(CAST(:ids AS uuid[])))
                AND ((CAST(:line AS uuid) IS NULL AND p.line_revision_id IS NULL)
                  OR (source_line.line_id=:line AND EXISTS(
                    SELECT 1 FROM app.case_line_revisions current_line
                    WHERE current_line.organization_id=x.organization_id
                      AND current_line.case_id=x.id AND current_line.line_id=:line
                      AND current_line.case_revision_id=:revision)))
           ORDER BY p.id LIMIT :limit""",
        org=org,
        case=case,
        revision=revision,
        field=field,
        line=line,
        ids=identities,
        limit=limit,
    )


def target(c, org, relation, identity, *, for_discovery=False):
    table, _ = RELATIONS[relation]
    fields = "*"
    if for_discovery:
        fields = (
            "id,organization_id,classifications,"
            + {
                "supplier": "source_record_id,supplier_id",
                "po": "source_record_id,supplier_id,po_number,currency",
                "po_line": "po_version_id,source_row_id,po_line_number,item_code,unit",
                "receipt": "source_row_id,receipt_id,receipt_line_id,supplier_id,po_number,po_line_number,item_code,unit",
                "email": "source_record_id",
            }[relation]
        )
    result = rows(
        c,
        "SELECT "
        + fields
        + " FROM app."
        + table
        + " WHERE organization_id=:org AND id=:id",
        org=org,
        id=identity,
    )
    if not result:
        invalid()
    value = result[0]
    if relation == "po_line":
        parent = rows(
            c,
            "SELECT * FROM app.purchase_order_versions WHERE organization_id=:org AND id=:id",
            org=org,
            id=value["po_version_id"],
        )[0]
        value.update(
            source_record_id=parent["source_record_id"],
            supplier_id=parent["supplier_id"],
            po_number=parent["po_number"],
            currency=parent["currency"],
        )
    elif relation == "receipt":
        source = rows(
            c,
            "SELECT source_record_id FROM app.source_rows WHERE organization_id=:org AND id=:id",
            org=org,
            id=value["source_row_id"],
        )[0]
        value["source_record_id"] = source["source_record_id"]
    doc = rows(
        c,
        "SELECT document_id FROM app.source_records WHERE organization_id=:org AND id=:id",
        org=org,
        id=value["source_record_id"],
    )[0]["document_id"]
    value["document_id"] = doc
    return value


def relation_of(link):
    return next(k for k, (_, column) in RELATIONS.items() if link.get(column))


def same(a, b):
    if isinstance(a, Decimal) or isinstance(b, Decimal):
        return a is not None and b is not None and Decimal(str(a)) == Decimal(str(b))
    return str(a) == str(b) if a is not None and b is not None else a is b


def link_public(link):
    return {
        k: str(v) if isinstance(v, UUID) else v
        for k, v in link.items()
        if k in {"id", "line_id", "state", "method", *LINK_COLUMNS}
    }


def compatible(relation, t, header, line, confirmed_po):
    def agrees(key, other):
        # Required identity references must actually exist, never match nulls.
        return t.get(key) is not None and other is not None and t[key] == other

    if relation == "supplier":
        return agrees("supplier_id", header.get("supplier_id"))
    if relation == "po":
        return (
            agrees("supplier_id", header.get("supplier_id"))
            and agrees("po_number", header.get("po_number"))
            and agrees("currency", header.get("currency"))
        )
    if relation == "po_line":
        return (
            confirmed_po is not None
            and t["po_version_id"] == confirmed_po
            and agrees("item_code", line.get("item_code"))
            and agrees("po_line_number", line.get("po_line_number"))
            and agrees("unit", line.get("unit"))
        )
    if relation == "receipt":
        return (
            confirmed_po is not None
            and all(agrees(k, header.get(k)) for k in ("supplier_id", "po_number"))
            and all(
                agrees(k, line.get(k)) for k in ("item_code", "po_line_number", "unit")
            )
        )
    return True


def unambiguous(c, org, batch, relation, t):
    """Never confirm one of multiple eligible logical-key interpretations."""
    table, _ = RELATIONS[relation]
    keys = {
        "supplier": ["supplier_id"],
        "po": ["supplier_id", "po_number"],
        "po_line": ["po_version_id", "po_line_number"],
        "receipt": ["receipt_id", "receipt_line_id"],
    }.get(relation)
    if not keys:
        return True
    if any(t.get(k) is None for k in keys):
        return False
    predicates = " AND ".join("v." + k + "=:" + k for k in keys)
    if relation in {"po_line", "receipt"}:
        source = "JOIN app.source_rows sr ON sr.organization_id=v.organization_id AND sr.id=v.source_row_id JOIN app.source_records s ON s.organization_id=sr.organization_id AND s.id=sr.source_record_id"
    else:
        source = "JOIN app.source_records s ON s.organization_id=v.organization_id AND s.id=v.source_record_id"
    count = scalar(
        c,
        "SELECT count(*) FROM app."
        + table
        + " v "
        + source
        + " JOIN app.batch_finalization_documents f ON f.organization_id=s.organization_id AND f.document_id=s.document_id WHERE v.organization_id=:org AND f.batch_id=:batch AND f.disposition='included' AND "
        + predicates,
        org=org,
        batch=batch,
        **{k: t[k] for k in keys},
    )
    return count == 1


def apply(c, p, case, command):
    owner(p)
    org = p.organization_id
    locked = checked(
        scalar(c, "SELECT app.lock_case_correction(:org,:case)", org=org, case=case)
    )
    digest = fingerprint(command)
    prior = rows(
        c,
        "SELECT payload_fingerprint,receipt FROM app.case_correction_commands WHERE organization_id=:org AND case_id=:case AND idempotency_key=:key",
        org=org,
        case=case,
        key=command.idempotency_key,
    )
    if prior:
        if prior[0]["payload_fingerprint"] != digest:
            raise AccessDenied(409, "idempotency_conflict")
        return prior[0]["receipt"]
    if str(locked["version"]) != command.expected_case_version:
        raise AccessDenied(409, "version_conflict")
    if locked["rejected_at"]:
        raise AccessDenied(409, "case_not_editable")
    revision = rows(
        c,
        "SELECT * FROM app.case_revisions WHERE organization_id=:org AND case_id=:case AND revision=:rev",
        org=org,
        case=case,
        rev=locked["input_revision"],
    )[0]
    line_rows = rows(
        c,
        "SELECT * FROM app.case_line_revisions WHERE organization_id=:org AND case_id=:case AND case_revision_id=:rev ORDER BY line_id",
        org=org,
        case=case,
        rev=revision["id"],
    )
    lines = {r["line_id"]: r for r in line_rows}
    header = {k: revision[k] for k in HEADER_FIELDS} | {
        "classifications": dict(revision["classifications"])
    }
    ops = []
    citations(
        c,
        org,
        UUID(locked["batch_id"]),
        [cid for op in [*command.fields, *command.links] for cid in op.citation_ids],
    )
    for op in command.fields:
        row = header if op.line_id is None else lines.get(op.line_id)
        if row is None:
            invalid()
        matched = field_sources(
            c,
            org,
            case,
            revision["id"],
            op.field,
            op.line_id,
            identities=op.citation_ids,
        )
        if len(matched) != len(op.citation_ids):
            invalid()
        value, classification = op.effective()
        # Existing adapters have used both present and valid; don't fabricate edits.
        previous_class = row["classifications"].get(op.field)
        if same(row[op.field], value) and (
            previous_class is None
            or isinstance(previous_class, str)
            and previous_class in {"present", "valid", classification}
        ):
            continue
        path = op.field if op.line_id is None else f"lines[{op.line_id}].{op.field}"
        ops.append(
            dict(
                target=path,
                before_value=jsonable_encoder(
                    row[op.field], custom_encoder={Decimal: str}
                ),
                after_value=value,
                replacement_raw=op.replacement_raw,
                citation_ids=[str(x) for x in op.citation_ids],
            )
        )
        row[op.field] = value
        row["classifications"] = {**row["classifications"], op.field: classification}
    links = effective_links(c, org, case, revision["id"])
    by_id = {x["id"]: x for x in links}
    explicit = set()
    for op in command.links:
        if op.line_id is not None and op.line_id not in lines:
            invalid()
        t = target(c, org, op.relation, op.target_id)
        if t["document_id"] not in citations(
            c, org, UUID(locked["batch_id"]), op.citation_ids
        ):
            invalid()
        _, column = RELATIONS[op.relation]
        existing = next(
            (
                x
                for x in links
                if x.get(column) == op.target_id and x.get("line_id") == op.line_id
            ),
            None,
        )
        if op.link_id is not None:
            existing = by_id.get(op.link_id)
            if (
                existing is None
                or existing.get(column) != op.target_id
                or existing.get("line_id") != op.line_id
            ):
                invalid()
        if op.action == "reject" and existing["state"] != "candidate":
            invalid()
        state = {
            "candidate": "candidate",
            "confirm": "confirmed",
            "reject": "rejected",
            "remove": None,
        }[op.action]
        if existing is not None and existing["state"] == state:
            continue
        if op.action == "confirm":
            if any(
                value
                in {
                    "malformed",
                    "excess_precision",
                    "out_of_range",
                    "unsupported",
                    "conflict",
                }
                for value in t.get("classifications", {}).values()
                if isinstance(value, str)
            ):
                invalid()
            if not unambiguous(c, org, UUID(locked["batch_id"]), op.relation, t):
                invalid()
            explicit.add((op.relation, op.line_id, op.target_id))
            if op.relation in {"supplier", "po", "po_line"}:
                for old in list(links):
                    if (
                        old.get(column)
                        and old.get("line_id") == op.line_id
                        and old["state"] == "confirmed"
                        and old is not existing
                    ):
                        new = {
                            **old,
                            "id": None,
                            "state": "candidate",
                            "method": "correction",
                        }
                        links.remove(old)
                        links.append(new)
                        ops.append(
                            dict(
                                target="links",
                                before_value=link_public(old),
                                after_value=link_public(new),
                                replacement_raw=None,
                                citation_ids=[str(x) for x in op.citation_ids],
                            )
                        )
        if existing is not None:
            links.remove(existing)
        new = None
        if state:
            new = dict.fromkeys(LINK_COLUMNS)
            new.update(
                id=None,
                line_id=op.line_id,
                state=state,
                method="correction",
                **{column: op.target_id},
            )
            links.append(new)
        ops.append(
            dict(
                target="links",
                before_value=link_public(existing) if existing else None,
                after_value=link_public(new) if new else None,
                replacement_raw=None,
                citation_ids=[str(x) for x in op.citation_ids],
            )
        )
    # Legacy ambiguity cannot be made authoritative by carrying it forward.
    groups = {}
    for link in links:
        relation = relation_of(link)
        if link["state"] == "confirmed" and relation in {"supplier", "po", "po_line"}:
            groups.setdefault((relation, link.get("line_id")), []).append(link)
    for group in groups.values():
        if len(group) < 2 or not ops:
            continue
        for old in group:
            new = {**old, "id": None, "state": "candidate", "method": "correction"}
            links.remove(old)
            links.append(new)
            ops.append(
                dict(
                    target="links",
                    before_value=link_public(old),
                    after_value=link_public(new),
                    replacement_raw=None,
                    citation_ids=[
                        str(x)
                        for x in [*command.fields, *command.links][0].citation_ids
                    ],
                )
            )
    po = next(
        (
            x["po_version_id"]
            for x in links
            if x.get("po_version_id") and x["state"] == "confirmed"
        ),
        None,
    )
    for link in list(links) if ops else []:
        if link["state"] != "confirmed":
            continue
        relation = relation_of(link)
        identity = link[RELATIONS[relation][1]]
        t = target(c, org, relation, identity)
        if not scalar(
            c,
            "SELECT app.correction_evidence_ready(:org,:batch,CAST(:docs AS uuid[]))",
            org=org,
            batch=locked["batch_id"],
            docs=[t["document_id"]],
        ):
            valid = False
        else:
            valid = compatible(
                relation, t, header, lines.get(link.get("line_id"), {}), po
            )
        if not valid:
            if (relation, link.get("line_id"), identity) in explicit:
                invalid()
            new = {**link, "id": None, "state": "candidate", "method": "correction"}
            links.remove(link)
            links.append(new)
            ops.append(
                dict(
                    target="links",
                    before_value=link_public(link),
                    after_value=link_public(new),
                    replacement_raw=None,
                    citation_ids=[
                        str(x)
                        for x in [*command.fields, *command.links][0].citation_ids
                    ],
                )
            )
    # A demoted PO invalidates PO-line confirmations too, independent of link order.
    if po is not None and not any(
        x.get("po_version_id") == po and x["state"] == "confirmed" for x in links
    ):
        for link in list(links):
            if link.get("po_line_version_id") and link["state"] == "confirmed":
                if (
                    "po_line",
                    link.get("line_id"),
                    link["po_line_version_id"],
                ) in explicit:
                    invalid()
                new = {**link, "id": None, "state": "candidate", "method": "correction"}
                links.remove(link)
                links.append(new)
                ops.append(
                    dict(
                        target="links",
                        before_value=link_public(link),
                        after_value=link_public(new),
                        replacement_raw=None,
                        citation_ids=[
                            str(x)
                            for x in [*command.fields, *command.links][0].citation_ids
                        ],
                    )
                )
    params = dict(
        org=org,
        case=case,
        expected=int(command.expected_case_version),
        key=command.idempotency_key,
        fingerprint=digest,
        rationale=command.rationale,
    )
    params.update(
        header=json.dumps(jsonable_encoder(header, custom_encoder={Decimal: str})),
        lines=json.dumps(
            jsonable_encoder(
                [
                    {
                        k: v
                        for k, v in r.items()
                        if k in LINE_FIELDS | {"line_id", "classifications"}
                    }
                    for r in line_rows
                ],
                custom_encoder={Decimal: str},
            )
        ),
        links=json.dumps(jsonable_encoder([link_public(x) for x in links])),
        operations=json.dumps(jsonable_encoder(ops)),
    )
    return checked(
        scalar(
            c,
            "SELECT app.publish_case_correction(:org,:case,:expected,:key,:fingerprint,:rationale,CAST(:header AS jsonb),CAST(:lines AS jsonb),CAST(:links AS jsonb),CAST(:operations AS jsonb))",
            **params,
        )
    )
