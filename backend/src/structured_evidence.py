"""Deterministic fixture-v0.1 adapters. No identities, labels, tools or authority."""

import csv
import io
import re
from datetime import date, timezone
from decimal import Decimal
from email import policy
from email.parser import BytesParser
from email.utils import parsedate_to_datetime

from src.evidence_profile import validate

SCHEMAS = {
    "invoice": (
        "source_invoice_record_id invoice_number supplier_id supplier_name "
        "remit_to_address po_number invoice_date currency tax shipping discount "
        "invoice_total line_number po_line_number item_code quantity unit unit_price "
        "line_amount"
    ).split(),
    "supplier": "supplier_id supplier_name email_domain remit_to_address".split(),
    "po": (
        "po_number supplier_id po_date currency po_line_number item_code description "
        "ordered_quantity unit unit_price"
    ).split(),
    "receipt": (
        "receipt_id receipt_line_id receipt_date supplier_id po_number po_line_number "
        "item_code received_quantity unit"
    ).split(),
}
HEADERS = {
    "invoice": SCHEMAS["invoice"][:12],
    "po": SCHEMAS["po"][:4],
}
STRUCTURAL = {
    "invoice": {"source_invoice_record_id", "line_number"},
    "supplier": {"supplier_id", "supplier_name"},
    "po": set(SCHEMAS["po"]) - {"po_date", "description"},
    "receipt": set(SCHEMAS["receipt"]) - {"receipt_date"},
}
NUMERIC = {
    "quantity": (3, 12),
    "ordered_quantity": (3, 12),
    "received_quantity": (3, 12),
    "unit_price": (4, 12),
    **dict.fromkeys(
        ["tax", "shipping", "discount", "invoice_total", "line_amount"], (2, 16)
    ),
}
INTEGER = {"line_number", "po_line_number", "receipt_line_id"}
TEXT = {"supplier_name", "remit_to_address", "email_domain", "description"}
DECIMAL = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z")
IDENTIFIER = re.compile(r"[A-Za-z0-9_./-]+\Z")
ORDER = ["malformed_value", "excess_precision", "out_of_range"]


class AdapterFailure(Exception):
    def __init__(self, reason):
        self.reason = reason
        super().__init__(reason)


def field_value(name, raw):
    """Return exact JSON-safe value, classification and every applicable code."""
    if raw == "":
        return None, "missing", []
    codes = []
    value = raw
    if name in NUMERIC:
        if not DECIMAL.fullmatch(raw):
            return None, "malformed", ["malformed_value"]
        number = Decimal(raw)
        scale, capacity = NUMERIC[name]
        parts = number.as_tuple()
        digits = list(parts.digits)
        exponent = parts.exponent
        while digits and digits[-1] == 0:
            digits.pop()
            exponent += 1
        if digits and exponent < -scale:
            codes.append("excess_precision")
        if number.copy_abs() >= Decimal("1e" + str(capacity)):
            codes.append("out_of_range")
        positive = name in {
            "quantity",
            "ordered_quantity",
            "received_quantity",
            "unit_price",
        }
        if number < 0 or (positive and number == 0):
            codes.append(
                "unsupported_input" if positive else "unsupported_negative_amount"
            )
        value = format(number, "f")
        if "." in value:
            value = value.rstrip("0").rstrip(".")
        if number == 0:
            value = "0"
    elif name in INTEGER:
        if not re.fullmatch(r"[1-9][0-9]*", raw):
            codes.append("malformed_value")
        elif len(raw) > 10 or int(raw) > 2147483647:
            codes.append("out_of_range")
        else:
            value = int(raw)
    elif name.endswith("_date"):
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", raw):
                raise ValueError
            date.fromisoformat(raw)
        except ValueError:
            codes.append("malformed_value")
    elif name == "currency":
        if raw != "USD":
            codes.append("unsupported_currency")
    elif name == "unit":
        if raw not in {"EA", "BOX"}:
            codes.append("unsupported_input")
    elif name in TEXT:
        if len(raw) > 4096:
            codes.append("out_of_range")
    else:
        if name != "source_invoice_record_id" and not IDENTIFIER.fullmatch(raw):
            codes.append("malformed_value")
        if "\x00" in raw:
            codes.append("malformed_value")
        if len(raw) > 256:
            codes.append("out_of_range")
    for code, classification in zip(
        ORDER, ["malformed", "excess_precision", "out_of_range"], strict=True
    ):
        if code in codes:
            return None, classification, codes
    return value, "unsupported" if codes else "present", codes


def finding(field, code, raw):
    return dict(
        field_path=field,
        category="unsupported" if code.startswith("unsupported") else "input",
        code=code,
        raw_value=raw,
    )


def comparable(row, field):
    classification = row["classifications"][field]
    value = (
        row["values"][field]
        if classification in {"present", "unsupported"}
        else row["fields"][field]
    )
    return classification, value


def csv_records(data):
    validate(data, "csv")
    text = data.decode("utf-8")
    lines = io.StringIO(text, newline="").readlines()
    reader = csv.reader(io.StringIO(text, newline=""), strict=True)
    try:
        header = next(reader)
    except StopIteration:
        raise AdapterFailure("invalid_mapping") from None
    kind = next((k for k, cols in SCHEMAS.items() if cols == header), None)
    if kind is None:
        raise AdapterFailure("invalid_mapping")
    previous = reader.line_num
    rows = []
    groups = {}
    for number, cells in enumerate(reader, 2):
        raw = "".join(lines[previous : reader.line_num])
        previous = reader.line_num
        if len(cells) != len(header):
            raise AdapterFailure("invalid_mapping")
        fields = dict(zip(header, cells, strict=True))
        values, classes, findings = {}, {}, []
        for field, cell in fields.items():
            value, classification, codes = field_value(field, cell)
            values[field], classes[field] = value, classification
            findings.extend(finding(field, code, cell) for code in codes)
            if classification == "missing" and field in STRUCTURAL[kind]:
                findings.append(
                    dict(
                        field_path=field,
                        category="structure",
                        code="missing_structural_field",
                        raw_value=cell,
                    )
                )
        grouping = "source_invoice_record_id" if kind == "invoice" else "po_number"
        group = values.get(grouping) if kind in HEADERS else f"row:{number}"
        if kind in HEADERS and classes[grouping] != "present":
            group = None
        if kind == "supplier" and classes["supplier_id"] != "present":
            group = None
        if kind == "receipt" and any(
            classes[x] != "present" for x in ["receipt_id", "receipt_line_id"]
        ):
            group = None
        row = dict(
            type="row",
            kind=kind,
            record=number,
            group=group,
            raw=raw,
            fields=fields,
            values=values,
            classifications=classes,
            findings=findings,
            references=[
                dict(
                    field_path=f,
                    location=dict(kind="csv", record=number, column=f),
                    text_raw=cell,
                )
                for f, cell in fields.items()
            ],
        )
        rows.append(row)
        if group is not None and kind in HEADERS:
            groups.setdefault(group, []).append(row)
    if not rows:
        raise AdapterFailure("invalid_mapping")
    for key, members in groups.items():
        first = members[0]
        vals = {f: first["values"][f] for f in HEADERS[kind]}
        classes = {f: first["classifications"][f] for f in HEADERS[kind]}
        for field in HEADERS[kind]:
            if len({comparable(m, field) for m in members}) > 1:
                vals[field], classes[field] = None, "structure_conflict"
                for member in members:
                    member["findings"].append(
                        dict(
                            field_path=field,
                            category="structure",
                            code="record_structure_conflict",
                            raw_value=member["fields"][field],
                        )
                    )
        if kind == "invoice":
            seen = {}
            for member in members:
                line = member["values"]["line_number"]
                if line is not None:
                    seen.setdefault(line, []).append(member)
            for repeats in seen.values():
                if len(repeats) > 1:
                    for member in repeats:
                        member["findings"].append(
                            dict(
                                field_path="line_number",
                                category="structure",
                                code="repeated_line_number",
                                raw_value=member["fields"]["line_number"],
                            )
                        )
        yield dict(
            type="group",
            kind=kind,
            group=key,
            values=vals,
            classifications=classes,
            findings=[],
            references=[],
        )
    # Reference conflicts remain separate interpretations, never summed or chosen.
    logical = {}
    key_fields = {
        "supplier": ["supplier_id"],
        "receipt": ["receipt_id", "receipt_line_id"],
        "po": ["po_number", "po_line_number"],
    }.get(kind)
    if key_fields:
        for row in rows:
            key = tuple(row["values"][f] for f in key_fields)
            if all(x is not None for x in key):
                logical.setdefault(key, []).append(row)
        for members in logical.values():
            if (
                len({tuple(comparable(m, f) for f in SCHEMAS[kind]) for m in members})
                > 1
            ):
                for member in members:
                    member["findings"].append(
                        dict(
                            field_path="record",
                            category="structure",
                            code="reference_key_conflict",
                            raw_value=None,
                        )
                    )
    yield from rows


def eml_records(data):
    validate(data, "eml")
    message = BytesParser(policy=policy.default).parsebytes(data)
    header_text = re.split(r"\r?\n\r?\n", data.decode("utf-8"), maxsplit=1)[0]
    headers = []
    for line in io.StringIO(header_text, newline="").readlines():
        if line.startswith((" ", "\t")):
            headers[-1]["value"] += line
        else:
            name, value = line.split(":", 1)
            headers.append(dict(name=name, value=value))
    for header in headers:
        header["value"] = header["value"].rstrip("\r\n")
    findings, values, classes, references = [], {}, {}, []
    for name, field in [
        ("From", "sender_raw"),
        ("Date", "date_raw"),
        ("Message-ID", "message_id_raw"),
        ("To", "recipient_raw"),
        ("Subject", "subject_raw"),
    ]:
        matches = [h["value"] for h in headers if h["name"].lower() == name.lower()]
        values[field] = matches[0] if len(matches) == 1 else None
        classes[field] = (
            "present"
            if len(matches) == 1
            else "missing"
            if not matches
            else "ambiguous"
        )
        if len(matches) > 1:
            findings.append(
                dict(
                    field_path=field,
                    category="structure",
                    code="repeated_header",
                    raw_value=None,
                )
            )
        if len(matches) == 1:
            raw = matches[0]
            references.append(
                dict(
                    field_path=field,
                    location=dict(
                        kind="eml",
                        part="header",
                        header_name=name,
                        start=0,
                        end=len(raw),
                    ),
                    text_raw=raw,
                )
            )
    sender, sent = None, None
    if values["sender_raw"] is not None:
        try:
            parsed = message["From"]
            addresses = parsed.addresses
            if (
                parsed.defects
                or len(addresses) != 1
                or not addresses[0].username
                or not addresses[0].domain
            ):
                raise ValueError("ambiguous sender metadata")
            candidate = addresses[0].addr_spec
            if not candidate.isascii():
                raise ValueError("unsupported mailbox metadata")
            sender = candidate
        except (ValueError, TypeError, AttributeError, LookupError):
            findings.append(
                finding("sender_raw", "malformed_value", values["sender_raw"])
            )
            classes["sender_raw"] = "malformed"
    if values["date_raw"] is not None:
        try:
            parsed = parsedate_to_datetime(values["date_raw"])
            if parsed.tzinfo is None:
                raise ValueError
            sent = parsed.astimezone(timezone.utc).isoformat()
        except (ValueError, OverflowError, TypeError):
            findings.append(finding("date_raw", "malformed_value", values["date_raw"]))
            classes["date_raw"] = "malformed"
    body = (message.get_payload(decode=True) or b"").decode(
        message.get_content_charset("utf-8")
    )
    body = body.replace("\r\n", "\n").replace("\r", "\n")
    values.update(body_canonical=body, normalization_version="eml-v1")
    references.append(
        dict(
            field_path="body_canonical",
            location=dict(
                kind="eml", part="body", header_name=None, start=0, end=len(body)
            ),
            text_raw=body,
        )
    )
    yield dict(
        type="email",
        kind="email",
        group="email",
        record=2,
        raw=data.decode("utf-8"),
        fields={h["name"]: h["value"] for h in headers},
        values=values,
        classifications=classes,
        findings=findings,
        references=references,
        headers_raw=headers,
        sender_address=sender,
        sent_at=sent,
    )


def records(data, profile):
    if profile == "txt":
        raise AdapterFailure("unsupported_layout")
    if profile == "pdf":
        raise AdapterFailure("extraction_deferred")
    if profile not in {"csv", "eml"}:
        raise AdapterFailure("invalid_mapping")
    yield from csv_records(data) if profile == "csv" else eml_records(data)
