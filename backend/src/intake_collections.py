"""Bounded, authority-scoped metadata collections; cursors never grant access."""

import base64
import binascii
import json
from datetime import datetime
from uuid import UUID

from sqlalchemy import text

from src.authorization import AccessDenied
from src.intake import batch


def boundary(query, kind, org, selected):
    if set(query) - {
        "limit",
        "cursor",
        *({"batch_id"} if kind == "documents" else set()),
    }:
        raise AccessDenied(422, "invalid_intake")
    try:
        raw = query.get("limit", "25")
        if not raw.isascii() or not raw.isdecimal() or not 1 <= int(raw) <= 100:
            raise ValueError()
        limit = int(raw)
        token = query.get("cursor")
        if token is None:
            return limit, None, None
        if not 1 <= len(token) <= 1024:
            raise ValueError()
        value = json.loads(base64.b64decode(token, altchars=b"-_", validate=True))
        if not isinstance(value, list) or len(value) != 6:
            raise ValueError()
        if value[:4] != [1, kind, str(org), selected]:
            raise ValueError()
        date = datetime.fromisoformat(value[4])
        if date.tzinfo is None:
            raise ValueError()
        return limit, date, UUID(value[5])
    except (ValueError, TypeError, binascii.Error, OverflowError):
        raise AccessDenied(422, "invalid_intake") from None


def collect(c, p, query, kind):
    selected = query.get("batch_id") if kind == "documents" else None
    limit, date, ident = boundary(query, kind, p.organization_id, selected)
    if selected is not None:
        try:
            UUID(selected)
        except (ValueError, TypeError):
            raise AccessDenied(422, "invalid_intake") from None
        batch(c, p, selected, lock=False)
    params = dict(org=p.organization_id, date=date, ident=ident, limit=limit + 1)
    if kind == "batches":
        sql = (
            "SELECT b.id,b.organization_id,b.name,b.state,b.created_at "
            "FROM app.batches b WHERE b.organization_id=:org"
        )
        alias = "b"
    else:
        sql = """SELECT d.id,d.organization_id,o.batch_id,b.name AS batch_name,
            d.occurrence_id,d.submitted_ordinal AS ordinal,d.filename,d.media_type,
            d.byte_count,d.created_at,d.state,d.failure_code,
            CASE WHEN v.document_id IS NOT NULL THEN jsonb_build_object(
              'state',v.state,'reason',v.reason,'detected_profile',v.detected_profile,
              'policy_version',v.policy_version)
              WHEN d.state='staged' THEN jsonb_build_object('state','pending') END
              AS validation,
            CASE WHEN n.document_id IS NOT NULL THEN jsonb_build_object(
              'state',n.state,'reason',n.reason,'adapter_version',n.adapter_version,
              'schema_version',n.schema_version,'record_count',n.record_count,
              'finding_count',n.finding_count) END AS normalization,
            COALESCE(f.disposition,'unfinalized') AS disposition
          FROM app.documents d
          JOIN app.ingestion_occurrences o ON o.organization_id=d.organization_id
            AND o.id=d.occurrence_id
          JOIN app.intake_operations op ON op.organization_id=o.organization_id
            AND op.occurrence_id=o.id AND op.state='admitted'
          JOIN app.batches b ON b.organization_id=o.organization_id AND b.id=o.batch_id
          LEFT JOIN app.document_validations v ON v.organization_id=d.organization_id
            AND v.document_id=d.id
          LEFT JOIN app.document_normalizations n ON n.organization_id=d.organization_id
            AND n.document_id=d.id AND n.adapter_version='structured-v1'
          LEFT JOIN app.batch_finalization_documents f
            ON f.organization_id=d.organization_id
            AND f.document_id=d.id
          WHERE d.organization_id=:org"""
        alias = "d"
        if selected is not None:
            sql += " AND o.batch_id=:selected"
            params["selected"] = UUID(selected)
    if date is not None:
        sql += f" AND ({alias}.created_at,{alias}.id)<(:date,:ident)"
    sql += f" ORDER BY {alias}.created_at DESC,{alias}.id DESC LIMIT :limit"
    rows = [dict(r) for r in c.execute(text(sql), params).mappings()]
    token = None
    if len(rows) > limit:
        last = rows[limit - 1]
        token = base64.urlsafe_b64encode(
            json.dumps(
                [
                    1,
                    kind,
                    str(p.organization_id),
                    selected,
                    last["created_at"].isoformat(),
                    str(last["id"]),
                ]
            ).encode()
        ).decode()
    return dict(items=rows[:limit], next_cursor=token)
