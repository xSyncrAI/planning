"""Snapshot integrity and normalized source consumption. No retrieval or labels."""

import base64
import csv
import hashlib
import io
import re
from datetime import timezone
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime

from src.contracts.extraction import (
    Citation,
    Finding,
    Location,
    NormalizedRecord,
    RawHeader,
)
from src.workflows.extraction_values import (
    HEADER,
    SCHEMAS,
    STRUCTURAL,
    findings,
    validate,
)


def csv_rows(data):
    rows = list(csv.reader(io.StringIO(data.decode("utf-8"), newline=""), strict=True))
    if not rows:
        raise ValueError("invalid_mapping")
    kind = next((k for k, v in SCHEMAS.items() if rows[0] == v), None)
    if kind is None or len(rows) < 2 or len(rows) > 1001:
        raise ValueError("invalid_mapping")
    if any(len(r) != len(rows[0]) for r in rows[1:]):
        raise ValueError("invalid_mapping")
    result = []
    for n, cells in enumerate(rows[1:], 2):
        fields = dict(zip(rows[0], cells, strict=True))
        values = {}
        classes = {}
        issues = []
        for name, raw in fields.items():
            val, cls, codes = validate(name, raw)
            values[name] = val
            classes[name] = cls
            if cls == "missing" and name in STRUCTURAL[kind]:
                codes.append("missing_structural_field")
            issues.extend(findings(name, raw, codes))
        group_field = "source_invoice_record_id" if kind == "invoice" else "po_number"
        group = (
            values[group_field]
            if kind in {"invoice", "po"} and classes[group_field] == "present"
            else None
        )
        if kind in {"supplier", "receipt"}:
            keys = (
                ["supplier_id"]
                if kind == "supplier"
                else ["receipt_id", "receipt_line_id"]
            )
            if all(classes[k] == "present" for k in keys):
                group = f"row:{n}"
        result.append(
            dict(
                kind=kind,
                record=n,
                group=group,
                fields=fields,
                values=values,
                classifications=classes,
                findings=issues,
                normalization_version="structured-v1",
            )
        )
    if kind in {"invoice", "po"}:
        header = HEADER if kind == "invoice" else SCHEMAS["po"][:4]
        groups = {r["group"] for r in result if r["group"] is not None}
        for group in groups:
            members = [r for r in result if r["group"] == group]
            for f in header:
                if (
                    len(
                        {
                            (
                                r["classifications"][f],
                                r["values"][f]
                                if r["classifications"][f] in {"present", "unsupported"}
                                else r["fields"][f],
                            )
                            for r in members
                        }
                    )
                    > 1
                ):
                    for r in members:
                        r["findings"].extend(
                            findings(f, r["fields"][f], ["record_structure_conflict"])
                        )
            if kind == "invoice":
                for r in members:
                    line = r["values"]["line_number"]
                    if (
                        line is not None
                        and sum(x["values"]["line_number"] == line for x in members) > 1
                    ):
                        r["findings"].extend(
                            findings(
                                "line_number",
                                r["fields"]["line_number"],
                                ["repeated_line_number"],
                            )
                        )
    keys = {
        "supplier": ["supplier_id"],
        "po": ["po_number", "po_line_number"],
        "receipt": ["receipt_id", "receipt_line_id"],
    }.get(kind)
    if keys:
        for r in result:
            key = tuple(r["values"][k] for k in keys)
            members = [x for x in result if tuple(x["values"][k] for k in keys) == key]

            def comparable(row):
                return tuple(
                    (
                        row["classifications"][field],
                        row["values"][field]
                        if row["classifications"][field] in {"present", "unsupported"}
                        else row["fields"][field],
                    )
                    for field in SCHEMAS[kind]
                )

            if all(v is not None for v in key) and any(
                comparable(x) != comparable(r) for x in members
            ):
                r["findings"].extend(
                    findings("record", None, ["reference_key_conflict"])
                )
    return result


def email_record(data):
    msg = BytesParser(policy=policy.default).parsebytes(data)
    if (
        msg.is_multipart()
        or msg.get_content_type() != "text/plain"
        or msg.get_content_charset("utf-8").lower() != "utf-8"
    ):
        raise ValueError("unsupported_layout")
    if msg.defects or msg.get("Content-Disposition") is not None:
        raise ValueError("unsupported_layout")
    decoded = data.decode("utf-8")
    head = re.split(r"\r?\n\r?\n", decoded, maxsplit=1)
    if len(head) != 2:
        raise ValueError("invalid_email")
    headers = []
    for line in io.StringIO(head[0], newline="").readlines():
        if line.startswith((" ", "\t")):
            if not headers:
                raise ValueError("invalid_email")
            headers[-1]["value"] += line
        else:
            name, value = line.split(":", 1)
            headers.append(dict(name=name, value=value))
    for h in headers:
        h["value"] = h["value"].rstrip("\r\n")
    fields = {}
    values = {}
    classes = {}
    issues = []
    locs = []
    mapping = {
        "From": "sender_raw",
        "Date": "date_raw",
        "Message-ID": "message_id_raw",
        "To": "recipient_raw",
        "Subject": "subject_raw",
    }
    for name, f in mapping.items():
        matches = [h["value"] for h in headers if h["name"].lower() == name.lower()]
        classes[f] = (
            "present" if len(matches) == 1 else "ambiguous" if matches else "missing"
        )
        values[f] = matches[0] if len(matches) == 1 else None
        if len(matches) > 1:
            issues.append(
                dict(
                    field_path=f,
                    category="structure",
                    code="repeated_header",
                    raw_value=None,
                )
            )
        if len(matches) == 1:
            fields[f] = matches[0]
            locs.append(
                (
                    Location(
                        kind="eml",
                        part="header",
                        header_name=name,
                        start=0,
                        end=len(matches[0]),
                    ),
                    matches[0],
                )
            )
    sender = sent = None
    if values["sender_raw"] is not None:
        try:
            h = msg["From"]
            ads = h.addresses
            if (
                h.defects
                or len(ads) != 1
                or not ads[0].username
                or not ads[0].domain
                or not ads[0].addr_spec.isascii()
            ):
                raise ValueError
            sender = ads[0].addr_spec
        except (ValueError, AttributeError, TypeError):
            classes["sender_raw"] = "malformed"
            issues.extend(
                findings("sender_raw", values["sender_raw"], ["malformed_value"])
            )
    if values["date_raw"] is not None:
        try:
            d = parsedate_to_datetime(values["date_raw"])
            if d.tzinfo is None:
                raise ValueError
            sent = d.astimezone(timezone.utc).isoformat()
        except (ValueError, OverflowError, TypeError):
            classes["date_raw"] = "malformed"
            issues.extend(findings("date_raw", values["date_raw"], ["malformed_value"]))
    body = (
        (msg.get_payload(decode=True) or b"")
        .decode("utf-8")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )
    values.update(
        body_canonical=body,
        normalization_version="eml-v1",
        sender_address=sender,
        sent_at=sent,
    )
    fields["body_canonical"] = body
    locs.append((Location(kind="eml", part="body", start=0, end=len(body)), body))
    return dict(
        kind="email",
        record=2,
        group="email",
        fields=fields,
        values=values,
        classifications=classes,
        findings=issues,
        normalization_version="eml-v1",
        headers_raw=headers,
    ), locs


def normalized(doc, data, ids):
    """Construct the documented consumer envelope, preserving supplied technical IDs."""
    if doc.profile == "csv":
        records = csv_rows(data)
        locations = [
            [
                (Location(kind="csv", record=r["record"], column=k), v)
                for k, v in r["fields"].items()
            ]
            for r in records
        ]
    elif doc.profile == "eml":
        r, loc = email_record(data)
        records = [r]
        locations = [loc]
    else:
        if doc.records:
            raise ValueError("unexpected_normalized_records")
        return ()
    if len(ids) != len(records):
        raise ValueError("record_count_mismatch")
    result = []
    for item, loc, sid in zip(records, locations, ids, strict=True):
        item = {
            **item,
            "headers_raw": tuple(RawHeader(**h) for h in item.get("headers_raw", [])),
        }
        result.append(
            NormalizedRecord(
                **{**item, "findings": tuple(Finding(**f) for f in item["findings"])},
                source_record_id=sid,
                references=tuple(
                    Citation(
                        document_id=doc.document_id,
                        occurrence_id=doc.occurrence_id,
                        source_record_id=sid,
                        content_hash=doc.content_hash,
                        location=location,
                        text_raw=t,
                    )
                    for location, t in loc
                ),
            )
        )
    return tuple(result)


def resolve(request):
    documents = {}
    total = 0
    for doc in request.documents:
        data = (
            base64.b64decode(doc.content, validate=True)
            if doc.profile == "pdf"
            else doc.content.encode("utf-8")
        )
        total += len(data)
        if total > 10_000_000:
            raise ValueError("snapshot_resource_limit")
        if hashlib.sha256(data).hexdigest() != doc.content_hash:
            raise ValueError("hash_mismatch")
        expected = normalized(doc, data, [r.source_record_id for r in doc.records])
        if expected != doc.records:
            raise ValueError("normalization_mismatch")
        documents[doc.document_id] = (doc, data)
    invoice = documents[request.invoice_document_id][0]
    if invoice.profile == "csv":
        rows = [
            r
            for r in invoice.records
            if r.kind == "invoice" and r.group == request.invoice_group
        ]
        if not rows or any(r.kind != "invoice" for r in invoice.records):
            raise ValueError("invoice_group_mismatch")
    elif request.invoice_group is not None:
        raise ValueError("unexpected_invoice_group")
    return documents
