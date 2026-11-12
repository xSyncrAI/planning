"""Bounded database-only inspection under transaction-bound read authority."""

import base64
import json
from datetime import datetime
from uuid import UUID

from fastapi.encoders import jsonable_encoder
from sqlalchemy import text
from starlette.responses import JSONResponse

from src.authorization import AccessDenied

PAGE_BYTES = 1024 * 1024
FRAGMENT = 16384
EVENT_FIELDS = {
    "batch_finalized": {
        "batch_id",
        "receipt_id",
        "included_count",
        "excluded_count",
        "version",
    },
    "intake_admitted": {"occurrence_id", "file_count"},
    "intake_cleanup": {"removed", "failed", "batch_id"},
    "validation_claimed": {"document_id", "claim_token"},
    "validation_succeeded": {"document_id", "claim_token", "reason"},
    "validation_failed": {"document_id", "claim_token", "reason"},
    "validation_retry_wait": {"document_id", "claim_token", "reason"},
    "normalization_claimed": {"document_id", "claim_token"},
    "normalization_succeeded": {"document_id", "records", "findings"},
    "normalization_failed": {"document_id", "reason"},
    "normalization_retry_wait": {"document_id", "reason"},
    "normalization_deferred": {"document_id", "reason"},
}


def uuid(value):
    try:
        return UUID(str(value))
    except ValueError:
        raise AccessDenied(404, "not_found") from None


def encode(value):
    return base64.urlsafe_b64encode(
        json.dumps(value, separators=(",", ":")).encode()
    ).decode()


def parameters(request, kind, org, resource):
    try:
        if (
            len(request.query_params.getlist("limit")) > 1
            or len(request.query_params.getlist("cursor")) > 1
        ):
            raise ValueError()
        limit = int(request.query_params.get("limit", "50"))
        if not 1 <= limit <= 100:
            raise ValueError()
        raw = request.query_params.get("cursor")
        if not raw:
            return limit, None
        if len(raw) > 2048:
            raise ValueError()
        value = json.loads(base64.b64decode(raw, altchars=b"-_", validate=True))
        if set(value) != {"scope", "upper", "last", "offset"} or value["scope"] != [
            kind,
            str(org),
            str(resource),
        ]:
            raise ValueError()
        for key in ("upper", "last"):
            if value[key] is not None:
                if (
                    len(value[key]) != 2
                    or datetime.fromisoformat(value[key][0]).tzinfo is None
                ):
                    raise ValueError()
                if datetime.fromisoformat(value[key][0]).isoformat() != value[key][0]:
                    raise ValueError()
                if str(UUID(value[key][1])) != value[key][1]:
                    raise ValueError()
        if (
            value["upper"] is None
            or type(value["offset"]) is not int
            or not 0 <= value["offset"] <= 100000000
        ):
            raise ValueError()
        if value["offset"] and (kind != "provenance" or value["last"] is None):
            raise ValueError()
        if value["last"] is not None and (
            datetime.fromisoformat(value["last"][0]),
            value["last"][1],
        ) > (datetime.fromisoformat(value["upper"][0]), value["upper"][1]):
            raise ValueError()
        return limit, value
    except (ValueError, TypeError, KeyError, UnicodeError):
        raise AccessDenied(422, "validation_error") from None


def key(row):
    return [row["created_at"].isoformat(), str(row["id"])]


def page(items, continuation, availability="available", reason=None):
    return dict(
        availability=availability,
        reason=reason,
        items=items,
        next_cursor=encode(continuation) if continuation else None,
    )


def response(value):
    body = json.dumps(
        jsonable_encoder(value), ensure_ascii=False, separators=(",", ":")
    ).encode()
    if len(body) > PAGE_BYTES:
        raise ValueError("Response bound exceeded")
    return JSONResponse(jsonable_encoder(value), headers={"Cache-Control": "no-store"})


def inspect(request, c, p, kind):
    resource = uuid(
        request.path_params["batch_id" if kind == "audit" else "document_id"]
    )
    params = dict(org=p.organization_id, id=resource)
    # Resource lookup follows owner authorization and independently respects RLS.
    if kind == "audit":
        exists = c.scalar(
            text("SELECT id FROM app.batches WHERE organization_id=:org AND id=:id"),
            params,
        )
        if not exists:
            raise AccessDenied(404, "not_found")
        ready(c, p.organization_id)
        source = (
            "app.intake_event_context x JOIN app.audit_events"
            " a ON a.id=x.event_id AND a.organization_id=x.or"
            "ganization_id"
        )
        select = (
            "a.id,a.created_at,a.actor_kind,a.user_id,a.uploa"
            "d_session_id,a.service_name,a.event_type,a.corre"
            "lation_id,a.metadata,x.batch_id,x.occurrence_id,"
            "x.document_id,x.normalization_id,x.claim_token,x"
            ".request_id,x.client_id,x.context_quality"
        )
        where = "x.organization_id=:org AND x.batch_id=:id"
        alias = "a"
    else:
        row = (
            c.execute(
                text(
                    "SELECT d.state,d.content_hash,v.state AS "
                    "validation_state,v.validated_hash,v.policy_version,o.s"
                    "tate AS admission_state,n.state AS "
                    "normalization_state,n.validated_hash AS normalized_hash,"
                    "n.policy_version AS normalization_policy,n.reason "
                    "FROM app.documents d LEFT "
                    "JOIN app.document_validations v ON "
                    "v.organization_id=d.organization_id AND "
                    "v.document_id=d.id LEFT JOIN app.intake_operations o "
                    "ON o.organization_id=d.organization_id AND "
                    "o.occurrence_id=d.occurrence_id LEFT JOIN "
                    "app.document_normalizations n ON "
                    "n.organization_id=d.organization_id AND "
                    "n.document_id=d.id WHERE d.organization_id=:org AND "
                    "d.id=:id"
                ),
                params,
            )
            .mappings()
            .first()
        )
        if row is None:
            raise AccessDenied(404, "not_found")
        ready(c, p.organization_id)
        if (
            row["state"] not in {"validated", "finalized"}
            or row["admission_state"] != "admitted"
            or row["validation_state"] != "succeeded"
            or row["policy_version"] != "evidence-v1"
            or row["validated_hash"] != row["content_hash"]
        ):
            return response(page([], None, "unavailable"))
        state = row["normalization_state"]
        if state == "succeeded" and (
            row["normalized_hash"] != row["validated_hash"]
            or row["normalization_policy"] != row["policy_version"]
        ):
            return response(page([], None, "unavailable"))
        if state != "succeeded":
            return response(
                page(
                    [],
                    None,
                    state if state in {"failed", "deferred"} else "pending",
                    row["reason"],
                )
            )
        source = "app.field_provenance f"
        select = (
            "f.id,f.created_at,f.document_id,f.source_row_id,"
            "f.normalization_reference_id,f.normalization_id,"
            "f.field_path,f.location_kind,f.record_number,f.c"
            "olumn_name,f.header_name,f.char_start,f.char_end"
            ",f.text_raw,f.text_normalized,f.method,f.uncerta"
            "inty,f.adapter_version,f.schema_version,f.method"
            "_version,f.source_processed_at"
        )
        where = (
            "f.organization_id=:org AND f.document_id=:id AND"
            " f.normalization_reference_id IS NOT NULL"
        )
        alias = "f"
    limit, cursor = parameters(request, kind, p.organization_id, resource)
    if cursor is None:
        upper = c.execute(
            text(
                f"SELECT {alias}.created_at,{alias}.id FROM {source} "
                f"WHERE {where} ORDER BY {alias}.created_at DESC,"
                f"{alias}.id DESC LIMIT 1"
            ),
            params,
        ).first()
        if upper is None:
            return response(page([], None))
        cursor = dict(
            scope=[kind, str(p.organization_id), str(resource)],
            upper=[upper[0].isoformat(), str(upper[1])],
            last=None,
            offset=0,
        )
    params.update(
        upper_time=datetime.fromisoformat(cursor["upper"][0]),
        upper_id=UUID(cursor["upper"][1]),
        limit=limit + 1,
    )
    filters = f" AND ({alias}.created_at,{alias}.id)<=(:upper_time,:upper_id)"
    if cursor["last"]:
        params.update(
            last_time=datetime.fromisoformat(cursor["last"][0]),
            last_id=UUID(cursor["last"][1]),
        )
        op = ">=" if cursor["offset"] else ">"
        filters += f" AND ({alias}.created_at,{alias}.id){op}(:last_time,:last_id)"
    if kind == "provenance":
        select = select.replace(
            "f.text_raw,f.text_normalized,",
            "substring(f.text_raw FROM (CASE WHEN f.id=:fragment_id "
            "THEN :fragment_start ELSE 0 END)+1 FOR :fragment_limit) AS text_raw,"
            "substring(f.text_normalized FROM (CASE WHEN f.id=:fragment_id "
            "THEN :fragment_start ELSE 0 END)+1 FOR :fragment_limit) "
            "AS text_normalized,length(f.text_raw) AS raw_length,"
            "length(f.text_normalized) AS normalized_length,",
        )
        params.update(
            fragment_id=UUID(cursor["last"][1]) if cursor["last"] else UUID(int=0),
            fragment_start=cursor["offset"],
            fragment_limit=FRAGMENT,
        )
    rows = (
        c.execute(
            text(
                f"SELECT {select} FROM {source} WHERE {where}{filters} "
                f"ORDER BY {alias}.created_at,{alias}.id LIMIT :limit"
            ),
            params,
        )
        .mappings()
        .all()
    )
    items = []
    following = None
    for index, row in enumerate(rows):
        if len(items) >= limit:
            following = dict(cursor, last=key(rows[index - 1]), offset=0)
            break
        item = dict(row)
        partial = None
        if kind == "audit":
            item["metadata"] = {
                k: v
                for k, v in item["metadata"].items()
                if k in EVENT_FIELDS.get(item["event_type"], set())
                and safe_metadata(k, v)
            }
            items.append(item)
        else:
            start = cursor["offset"] if cursor["last"] == key(row) else 0
            raw = item.pop("text_raw")
            normalized = item.pop("text_normalized")
            # Both exact text representations have independent fragment coordinates.
            raw_length = item.pop("raw_length")
            normalized_length = item.pop("normalized_length")
            total = max(raw_length, normalized_length or 0)
            if start > total:
                raise AccessDenied(422, "validation_error")
            end = min(total, start + FRAGMENT)
            item.update(
                text_raw=raw,
                text_normalized=normalized,
                fragment_start=start,
                fragment_end=end,
                text_raw_length=raw_length,
                text_normalized_length=normalized_length,
                complete=end == total,
            )
            items.append(item)
            if end < total:
                partial = dict(cursor, last=key(row), offset=end)
        candidate = page(items, None)
        if (
            len(json.dumps(jsonable_encoder(candidate), ensure_ascii=True).encode())
            > PAGE_BYTES - 8192
        ):
            items.pop()
            if not items:
                raise ValueError("Metadata exceeds page bound")
            following = dict(cursor, last=key(rows[index - 1]), offset=0)
            break
        if partial is not None:
            following = partial
            break
    return response(page(items, following))


def safe_metadata(name, value):
    if name in {"document_id", "occurrence_id", "batch_id", "receipt_id"}:
        try:
            return isinstance(value, str) and str(UUID(value)) == value.lower()
        except ValueError:
            return False
    if name == "reason":
        return (
            value is None
            or isinstance(value, str)
            and value
            in {
                "empty_file",
                "type_mismatch",
                "malformed_content",
                "unsupported_content",
                "unsafe_content",
                "malware_detected",
                "validation_resource_limit",
                "storage_integrity",
                "scanner_unavailable",
                "scanner_error",
                "invalid_mapping",
                "unsupported_layout",
                "extraction_deferred",
                "normalization_resource_limit",
                "dependency_unavailable",
            }
        )
    return type(value) is int and 0 <= value < 10**12


def ready(connection, organization):
    if not connection.scalar(
        text("SELECT app.intake_provenance_ready(:org)"), dict(org=organization)
    ):
        raise AccessDenied(503, "dependency_unavailable")
