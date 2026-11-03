"""Fixture contract v0.1 constants used for layout and formatting only.

Nothing here evaluates a check or decides an outcome.
"""

import re
from decimal import ROUND_HALF_UP, Decimal, localcontext

# Contract §6 column order.
INVOICE_COLUMNS = (
    "source_invoice_record_id",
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
    "line_number",
    "po_line_number",
    "item_code",
    "quantity",
    "unit",
    "unit_price",
    "line_amount",
)
HEADER_FIELDS = INVOICE_COLUMNS[1:12]
LINE_FIELDS = INVOICE_COLUMNS[12:]
SUPPLIER_COLUMNS = ("supplier_id", "supplier_name", "email_domain", "remit_to_address")
PO_COLUMNS = (
    "po_number",
    "supplier_id",
    "po_date",
    "currency",
    "po_line_number",
    "item_code",
    "description",
    "ordered_quantity",
    "unit",
    "unit_price",
)
RECEIPT_COLUMNS = (
    "receipt_id",
    "receipt_line_id",
    "receipt_date",
    "supplier_id",
    "po_number",
    "po_line_number",
    "item_code",
    "received_quantity",
    "unit",
)

# Contract §10.2 checks grouped by their scope column only (design D7).
INVOICE_CHECKS = (
    "record_structure",
    "required_fields",
    "currency_supported",
    "supplier_identity",
    "po_link",
    "duplicate_detection",
    "invoice_total_arithmetic",
)
LINE_CHECKS = (
    "required_fields",
    "line_arithmetic",
    "po_line_link",
    "unit_compatibility",
    "unit_price_vs_po",
)
PO_LINE_CHECKS = ("receipt_coverage", "po_quantity_ceiling")

RESULTS = ("pass", "fail", "unable_to_evaluate")
# Reason codes the contract names for unable results (§10.2); no others are invented.
UNABLE_CODES = ("missing_required_field", "supplier_unresolved", "missing_po")
ISSUE_CATEGORIES = ("business", "input", "unsupported")
FIELD_CLASSES = (
    "present",
    "missing",
    "malformed",
    "excess_precision",
    "out_of_range",
    "unsupported",
    "conflict",
)
DEMAND_CLASSES = ("confirmed", "potential", "repeated_mapping", "unbounded")
MONEY_FIELDS = ("tax", "shipping", "discount", "invoice_total", "line_amount")

DECIMAL_TEXT = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")


def canonical(text: str) -> str:
    """Value-preserving canonical decimal string (trailing zeros removed; -0 is 0)."""
    if not DECIMAL_TEXT.fullmatch(text):
        raise ValueError(f"Not a canonical-lexical decimal: {text!r}")
    integer, _, fraction = text.partition(".")
    fraction = fraction.rstrip("0")
    result = integer + ("." + fraction if fraction else "")
    return "0" if result in ("0", "-0") else result


def money_display(exact: str) -> str:
    with localcontext() as context:
        context.prec = 80
        return str(Decimal(exact).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def construct_line_amount(quantity: str, unit_price: str) -> str:
    """Construct a valid stated amount under §11 (per-line ROUND_HALF_UP to 2 places)."""
    with localcontext() as context:
        context.prec = 80
        product = Decimal(quantity) * Decimal(unit_price)
        return str(product.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def construct_total(line_amounts, tax: str, shipping: str, discount: str) -> str:
    with localcontext() as context:
        context.prec = 80
        total = sum((Decimal(a) for a in line_amounts), Decimal("0"))
        total = total + Decimal(tax) + Decimal(shipping) - Decimal(discount)
        return str(total.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))
