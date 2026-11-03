"""Page layouts and value boxes (design R5).

Coordinates are PDF points with the origin at the top-left of the page and y increasing
downward (contract §9). A placement's box is computed from the committed core-font metric
table, never read back from a parser, so labels do not depend on the writer version.
"""

import hashlib
import json
from decimal import Decimal
from pathlib import Path

ASSET = Path(__file__).resolve().parent / "assets" / "core-font-metrics.json"
PAGE_WIDTH, PAGE_HEIGHT = Decimal(612), Decimal(792)
MARGIN = Decimal(36)
REGULAR, BOLD = "Helvetica", "Helvetica-Bold"
PRINTABLE = {chr(c) for c in range(32, 127)}
MAX_LINES = 5

_METRICS = json.loads(ASSET.read_text())["fonts"]


class LayoutError(ValueError):
    pass


def metrics_digest():
    return hashlib.sha256(ASSET.read_bytes()).hexdigest()


def text_width(text, font, size):
    widths = _METRICS[font]["widths"]
    for char in text:
        if char not in PRINTABLE:
            raise LayoutError(f"unsupported character {char!r} in {text!r}")
    return Decimal(sum(widths[c] for c in text)) * Decimal(size) / 1000


def box(x0, baseline, width, font, size):
    font_metrics = _METRICS[font]
    top = baseline - Decimal(font_metrics["ascent"]) * Decimal(size) / 1000
    bottom = baseline - Decimal(font_metrics["descent"]) * Decimal(size) / 1000
    return [x0, top, x0 + width, bottom]


class Placement:
    """One string drawn at a position; `target` names the field it carries, if any."""

    __slots__ = ("text", "font", "size", "x0", "baseline", "width", "target", "region")

    def __init__(self, text, font, size, x, baseline, align="left", target=None, region=None):
        self.text, self.font, self.size = text, font, int(size)
        self.width = text_width(text, font, size)
        x = Decimal(x)
        self.x0 = x if align == "left" else x - self.width
        self.baseline = Decimal(baseline)
        self.target = target
        self.region = region
        if region is not None:
            low, high = (Decimal(v) for v in region)
            if self.x0 < low or self.x0 + self.width > high:
                raise LayoutError(f"{text!r} overflows its column {region}")
        if self.x0 < MARGIN or self.x0 + self.width > PAGE_WIDTH - MARGIN:
            raise LayoutError(f"{text!r} crosses the page margin")

    def box(self, start=0, end=None):
        """Box of text[start:end]; a substring box starts after the width of its prefix."""
        end = len(self.text) if end is None else end
        x0 = self.x0 + text_width(self.text[:start], self.font, self.size)
        return box(x0, self.baseline, text_width(self.text[start:end], self.font, self.size), self.font, self.size)


# ----- invoice layouts (contract §8.2) -------------------------------------------------------------
# Header rows: (label, field). Columns: (label, field, x, align, region). Totals: (label, field).
LAYOUTS = {
    "P1": {
        "title": ("INVOICE", BOLD, 16, 54, 72),
        "supplier_name": (BOLD, 11, 54, 96, (54, 300)),
        "remit_to_address": (REGULAR, 10, 54, 111, (54, 300)),
        "header": {
            "label_x": 54,
            "value_x": 150,
            "region": (150, 330),
            "size": 10,
            "first": 140,
            "step": 15,
            "rows": [
                ("Invoice No:", "invoice_number"),
                ("Invoice Date:", "invoice_date"),
                ("PO Number:", "po_number"),
                ("Supplier ID:", "supplier_id"),
                ("Currency:", "currency"),
            ],
        },
        "table": {
            "header_baseline": 240,
            "first": 258,
            "step": 16,
            "size": 9,
            "columns": [
                ("Line", "line_number", 54, "left", (54, 86)),
                ("PO Line", "po_line_number", 90, "left", (90, 136)),
                ("Item", "item_code", 140, "left", (140, 260)),
                ("Qty", "quantity", 300, "right", (262, 300)),
                ("Unit", "unit", 315, "left", (315, 360)),
                ("Unit Price", "unit_price", 440, "right", (362, 440)),
                ("Amount", "line_amount", 558, "right", (450, 558)),
            ],
        },
        "totals": {
            "label_x": 400,
            "value_x": 558,
            "region": (460, 558),
            "size": 10,
            "first": 360,
            "step": 15,
            "rows": [
                ("Subtotal", None),
                ("Tax", "tax"),
                ("Shipping", "shipping"),
                ("Discount", "discount"),
                ("Total", "invoice_total"),
            ],
        },
    },
    "P2": {
        "title": ("Invoice", BOLD, 18, 54, 72),
        "supplier_name": (BOLD, 11, 320, 72, (320, 558)),
        "remit_to_address": (REGULAR, 9, 320, 86, (320, 558)),
        "header": {
            "label_x": 320,
            "value_x": 420,
            "region": (420, 558),
            "size": 9,
            "first": 110,
            "step": 14,
            "rows": [
                ("Bill #", "invoice_number"),
                ("Dated", "invoice_date"),
                ("Purchase Order Ref", "po_number"),
                ("Vendor Code", "supplier_id"),
                ("Currency", "currency"),
            ],
        },
        "table": {
            "header_baseline": 210,
            "first": 228,
            "step": 16,
            "size": 9,
            "columns": [
                ("No.", "line_number", 54, "left", (54, 74)),
                ("Item", "item_code", 78, "left", (78, 140)),
                ("Description", "description", 144, "left", (144, 300)),
                ("Qty", "quantity", 340, "right", (302, 340)),
                ("Unit", "unit", 348, "left", (348, 378)),
                ("Price", "unit_price", 450, "right", (380, 450)),
                ("PO Line", "po_line_number", 460, "left", (460, 500)),
                ("Total", "line_amount", 558, "right", (502, 558)),
            ],
        },
        "totals": {
            "label_x": 54,
            "value_x": 260,
            "region": (150, 260),
            "size": 9,
            "first": 330,
            "step": 14,
            "rows": [
                ("Net", None),
                ("Sales Tax", "tax"),
                ("Freight", "shipping"),
                ("Less Discount", "discount"),
                ("Amount Due", "invoice_total"),
            ],
        },
    },
}


def invoice_placements(source, descriptions):
    """Placements for one invoice source (017 render document).

    A missing header field omits its label and value; a missing line field leaves its cell
    empty. Descriptions and subtotals are display-only and carry no target.
    """
    layout = LAYOUTS[source["layout"]]
    header, lines = source["header"], source["lines"]
    if not 1 <= len(lines) <= MAX_LINES:
        raise LayoutError(f"{len(lines)} lines; layouts allow 1 to {MAX_LINES}")
    out = []
    text, font, size, x, baseline = layout["title"]
    out.append(Placement(text, font, size, x, baseline))
    for field in ("supplier_name", "remit_to_address"):
        font, size, x, baseline, region = layout[field]
        if field in header:
            out.append(Placement(header[field], font, size, x, baseline, target=("header", field), region=region))
    spec = layout["header"]
    for index, (label, field) in enumerate(spec["rows"]):
        if field not in header:
            continue
        baseline = spec["first"] + index * spec["step"]
        out.append(Placement(label, REGULAR, spec["size"], spec["label_x"], baseline))
        out.append(
            Placement(
                header[field],
                REGULAR,
                spec["size"],
                spec["value_x"],
                baseline,
                target=("header", field),
                region=spec["region"],
            )
        )
    table = layout["table"]
    for label, _field, x, align, _region in table["columns"]:
        out.append(Placement(label, BOLD, table["size"], x, table["header_baseline"], align))
    for row, line in enumerate(lines):
        baseline = table["first"] + row * table["step"]
        for _label, field, x, align, region in table["columns"]:
            if field == "description":
                value = descriptions.get(line.get("item_code"), "")
                if value:
                    out.append(Placement(value, REGULAR, table["size"], x, baseline, align, region=region))
                continue
            if field in line:
                out.append(
                    Placement(line[field], REGULAR, table["size"], x, baseline, align, ("line", row, field), region)
                )
    totals = layout["totals"]
    for index, (label, field) in enumerate(totals["rows"]):
        baseline = totals["first"] + index * totals["step"]
        if field is None:
            amounts = [line.get("line_amount") for line in lines]
            if any(a is None for a in amounts):
                continue
            value = f"{sum(Decimal(a) for a in amounts):.2f}"
            target = None
        elif field in header:
            value, target = header[field], ("header", field)
        else:
            continue
        font = BOLD if field == "invoice_total" else REGULAR
        out.append(Placement(label, font, totals["size"], totals["label_x"], baseline))
        out.append(
            Placement(value, font, totals["size"], totals["value_x"], baseline, "right", target, totals["region"])
        )
    _check_overlaps(out)
    return out


def supporting_placements(body):
    """Layout S1: a non-invoice, one-page evidence document showing its source text."""
    out = [Placement(body, REGULAR, 11, 54, 100, region=(54, 576))]
    _check_overlaps(out)
    return out


def _check_overlaps(placements):
    boxes = [p.box() for p in placements]
    for i, a in enumerate(boxes):
        for b in boxes[i + 1 :]:
            if a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]:
                raise LayoutError("text boxes overlap")


def rounded(box_values):
    """Box coordinates as 3-decimal floats for JSON labels and the wire `PdfLocation`."""
    return [float(round(v, 3)) for v in box_values]
