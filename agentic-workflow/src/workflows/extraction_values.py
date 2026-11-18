"""Fixture-v0.1 validation, independent of models and application imports."""

import re
from datetime import date
from decimal import Decimal

SCHEMAS = {
    "invoice": (
        "source_invoice_record_id invoice_number supplier_id supplier"
        "_name remit_to_address po_number invoice_date currency tax s"
        "hipping discount invoice_total line_number po_line_number it"
        "em_code quantity unit unit_price line_amount"
    ).split(),
    "supplier": "supplier_id supplier_name email_domain remit_to_address".split(),
    "po": (
        "po_number supplier_id po_date currency po_line_number item_c"
        "ode description ordered_quantity unit unit_price"
    ).split(),
    "receipt": (
        "receipt_id receipt_line_id receipt_date supplier_id po_numbe"
        "r po_line_number item_code received_quantity unit"
    ).split(),
}
HEADER = tuple(SCHEMAS["invoice"][:12])
LINE = tuple(SCHEMAS["invoice"][12:])
GATE = set(SCHEMAS["invoice"]) - {
    "source_invoice_record_id",
    "supplier_name",
    "remit_to_address",
}
STRUCTURAL = {
    "invoice": {"source_invoice_record_id", "line_number"},
    "supplier": {"supplier_id", "supplier_name"},
    "po": set(SCHEMAS["po"]) - {"po_date", "description"},
    "receipt": set(SCHEMAS["receipt"]) - {"receipt_date"},
}
NUMERIC = {
    **dict.fromkeys(["quantity", "ordered_quantity", "received_quantity"], (3, 12)),
    "unit_price": (4, 12),
    **dict.fromkeys(
        ["tax", "shipping", "discount", "invoice_total", "line_amount"], (2, 16)
    ),
}
TEXT = {"supplier_name", "remit_to_address", "email_domain", "description"}
INTEGER = {"line_number", "po_line_number", "receipt_line_id"}
NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?\Z")


def validate(name, raw, *, formatted=False):
    if raw is None or raw == "":
        return None, "missing", []
    text = raw
    if formatted and name in NUMERIC:
        if re.fullmatch(
            r"\$?-?(?:0|[1-9][0-9]*|[1-9][0-9]{0,2}(?:,[0-9]{3})+)(?:\.[0-9]+)?", raw
        ):
            text = raw.replace("$", "").replace(",", "")
    codes = []
    value = text
    if name in NUMERIC:
        if not NUMBER.fullmatch(text):
            return None, "malformed", ["malformed_value"]
        number = Decimal(text)
        scale, capacity = NUMERIC[name]
        fraction = text.partition(".")[2].rstrip("0")
        if len(fraction) > scale:
            codes.append("excess_precision")
        if number.copy_abs() >= Decimal(10) ** capacity:
            codes.append("out_of_range")
        if number < 0:
            codes.append(
                "unsupported_negative_amount" if scale == 2 else "unsupported_input"
            )
        if number == 0 and name in {
            "quantity",
            "ordered_quantity",
            "received_quantity",
            "unit_price",
        }:
            codes.append("unsupported_input")
        # No Decimal.normalize(): its context can round large exact inputs.
        value = format(number, "f")
        if "." in value:
            value = value.rstrip("0").rstrip(".")
        if number == 0:
            value = "0"
    elif name in INTEGER:
        if not re.fullmatch(r"[1-9][0-9]*", text):
            codes.append("malformed_value")
        elif len(text) > 10 or int(text) > 2147483647:
            codes.append("out_of_range")
        else:
            value = int(text)
    elif name.endswith("_date"):
        try:
            if not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", text):
                raise ValueError
            date.fromisoformat(text)
        except ValueError:
            codes.append("malformed_value")
    elif name == "currency":
        if text != "USD":
            codes.append("unsupported_currency")
    elif name == "unit":
        if text not in {"EA", "BOX"}:
            codes.append("unsupported_input")
    elif name in TEXT:
        if len(text) > 4096:
            codes.append("out_of_range")
    else:
        if "\0" in text or (
            name != "source_invoice_record_id"
            and not re.fullmatch(r"[A-Za-z0-9_./-]+", text)
        ):
            codes.append("malformed_value")
        if len(text) > 256:
            codes.append("out_of_range")
    for code in ["malformed_value", "excess_precision", "out_of_range"]:
        if code in codes:
            return None, ("malformed" if code == "malformed_value" else code), codes
    return value, "unsupported" if codes else "present", codes


def findings(name, raw, codes, path=None):
    return [
        dict(
            field_path=path or name,
            category="unsupported"
            if c.startswith("unsupported")
            else "structure"
            if c
            in {
                "missing_structural_field",
                "record_structure_conflict",
                "repeated_line_number",
                "reference_key_conflict",
            }
            else "input",
            code=c,
            raw_value=raw,
        )
        for c in codes
    ]
