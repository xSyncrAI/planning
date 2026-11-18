"""PDF text regions derived from printed labels/column anchors, not fixture targets."""

import io
from importlib.metadata import version

import pdfplumber

from src.workflows.extraction_values import HEADER, LINE

PARSER_VERSION = "pdf-regions-v1/pdfplumber-" + version("pdfplumber")
HEADERS = {
    "P1": {
        "Invoice No:": "invoice_number",
        "Invoice Date:": "invoice_date",
        "PO Number:": "po_number",
        "Supplier ID:": "supplier_id",
        "Currency:": "currency",
    },
    "P2": {
        "Bill #": "invoice_number",
        "Dated": "invoice_date",
        "Purchase Order Ref": "po_number",
        "Vendor Code": "supplier_id",
        "Currency": "currency",
    },
}
TOTALS = {
    "P1": {
        "Subtotal": None,
        "Tax": "tax",
        "Shipping": "shipping",
        "Discount": "discount",
        "Total": "invoice_total",
    },
    "P2": {
        "Net": None,
        "Sales Tax": "tax",
        "Freight": "shipping",
        "Less Discount": "discount",
        "Amount Due": "invoice_total",
    },
}
COLUMNS = {
    "P1": [
        ("Line", "line_number", False),
        ("PO Line", "po_line_number", False),
        ("Item", "item_code", False),
        ("Qty", "quantity", True),
        ("Unit", "unit", False),
        ("Unit Price", "unit_price", True),
        ("Amount", "line_amount", True),
    ],
    "P2": [
        ("No.", "line_number", False),
        ("Item", "item_code", False),
        ("Description", None, False),
        ("Qty", "quantity", True),
        ("Unit", "unit", False),
        ("Price", "unit_price", True),
        ("PO Line", "po_line_number", False),
        ("Total", "line_amount", True),
    ],
}


def rows_for(page):
    words = page.extract_words(x_tolerance=1, y_tolerance=2, keep_blank_chars=False)
    rows = []
    for w in sorted(words, key=lambda w: (round(w["top"], 1), w["x0"])):
        row = next((r for r in rows if abs(r[0]["top"] - w["top"]) < 3), None)
        if row is None:
            row = []
            rows.append(row)
        row.append(w)
    return [sorted(r, key=lambda w: w["x0"]) for r in rows]


def find_label(row, label):
    tokens = label.split()
    for i in range(len(row) - len(tokens) + 1):
        if [w["text"] for w in row[i : i + len(tokens)]] == tokens:
            return i, i + len(tokens)
    return None


def parse_pdf(data):
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        if len(pdf.pages) != 1:
            raise ValueError("unsupported_layout")
        p = pdf.pages[0]
        if p.rotation or p.images or not p.chars:
            raise ValueError("unsupported_layout")
        rows = rows_for(p)
        table = next(
            (
                r
                for r in rows
                if find_label(r, "Qty")
                and find_label(r, "Item")
                and find_label(r, "Unit")
            ),
            None,
        )
        if table is None:
            raise ValueError("unsupported_layout")
        layout = (
            "P2"
            if find_label(table, "No.")
            else "P1"
            if find_label(table, "Line")
            else None
        )
        if layout is None:
            raise ValueError("unsupported_layout")
        anchors = []
        for label, field, right in COLUMNS[layout]:
            found = find_label(table, label)
            if found is None:
                raise ValueError("unsupported_layout")
            i, j = found
            anchors.append(
                (field, table[j - 1]["x1"] if right else table[i]["x0"], right)
            )
        regions = []

        def add(path, words):
            if not words:
                return
            # Separate fragments preserve source strings and individual boxes.
            for w in words:
                regions.append(
                    dict(
                        region=f"r{len(regions) + 1}",
                        field_path=path,
                        text=w["text"],
                        page=1,
                        bbox=[float(w[k]) for k in ("x0", "top", "x1", "bottom")],
                    )
                )

        header_rows = []
        for row in rows:
            if row[0]["top"] >= table[0]["top"]:
                continue
            for label, field in HEADERS[layout].items():
                found = find_label(row, label)
                if found:
                    i, j = found
                    header_rows.append((row, i))
                    add("header." + field, row[j:])
        if not header_rows:
            raise ValueError("unsupported_layout")
        header_top = min(r[0]["top"] for r, _ in header_rows)
        header_x = min(r[i]["x0"] for r, i in header_rows)
        intro = []
        for row in rows:
            if row[0]["top"] >= header_top:
                continue
            subset = [
                w
                for w in row
                if w["x0"] >= header_x - 1 and w["text"].lower() != "invoice"
            ]
            if subset:
                intro.append(subset)
        if intro:
            add("header.supplier_name", intro[0])
            for row in intro[1:]:
                add("header.remit_to_address", row)
        totals = []
        for row in rows:
            if row[0]["top"] <= table[0]["top"]:
                continue
            for label, field in TOTALS[layout].items():
                found = find_label(row, label)
                if found:
                    _, j = found
                    totals.append(row[0]["top"])
                    if field:
                        add("header." + field, row[j:])
                    break
        if not totals:
            raise ValueError("unsupported_layout")
        body = [r for r in rows if table[0]["top"] + 3 < r[0]["top"] < min(totals) - 3]
        if not 1 <= len(body) <= 5:
            raise ValueError("unsupported_layout")
        for n, row in enumerate(body, 1):
            cells = {f: [] for f, _, _ in anchors if f}
            for w in row:
                # Match the printed left/right column anchor, independently of value.
                f, _, _ = min(
                    anchors, key=lambda a: abs((w["x1"] if a[2] else w["x0"]) - a[1])
                )
                if f:
                    cells[f].append(w)
            for f, words in cells.items():
                add(f"lines.{n}.{f}", words)
        # Every printed line has a technical ordinal even if line_number is absent.
        paths = [f"header.{f}" for f in HEADER if f != "source_invoice_record_id"] + [
            f"lines.{n}.{f}" for n in range(1, len(body) + 1) for f in LINE
        ]
        return dict(
            parser_version=PARSER_VERSION,
            layout=layout,
            regions=regions,
            field_paths=paths,
            line_count=len(body),
        )
