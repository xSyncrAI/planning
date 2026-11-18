import asyncio
import io
import sys
from pathlib import Path

import pytest
from reportlab.pdfgen import canvas

from src.contracts.extraction import ExtractionRequest, Proposal, ProposalField
from src.workflows.extraction import ExtractionRunner, pdf_citation, verify_proposal
from src.workflows.extraction_parser import parse
from src.workflows.extraction_pdf import parse_pdf
from tests.extraction.helpers import request

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/extraction"


def scripted(doc, parsed):
    fields = []
    for path in parsed["field_paths"]:
        regions = [r for r in parsed["regions"] if r["field_path"] == path]
        refs = tuple(pdf_citation(doc, r, 0, len(r["text"])) for r in regions)
        fields.append(
            ProposalField(
                field_path=path,
                raw=" ".join(r.text_raw for r in refs) if refs else None,
                uncertain=False,
                references=refs,
            )
        )
    return Proposal(fields=tuple(fields))


class Scripted:
    async def extract(self, doc, parsed, timeout):
        return scripted(doc, parsed)


async def local_parser(data, timeout):
    return parse_pdf(data)


@pytest.mark.parametrize(
    "name,count,missing",
    [("classic", 1, False), ("variant", 1, False), ("five-missing-tax", 5, True)],
)
def test_pdf_fields_and_provenance(name, count, missing):
    req = ExtractionRequest.model_validate_json(
        (EXAMPLES / f"{name}-request.json").read_bytes()
    )
    result = ExtractionRunner(Scripted(), parser=local_parser)(req)
    assert len(result.fields) == 11 + 7 * count
    assert bool(result.blockers) == missing
    assert result.production_eligible is False
    assert result.parser_version.startswith("pdf-regions-v1/")
    assert len(result.attempts) == 1
    fields = {f.field_path: f for f in result.fields}
    assert fields["lines.1.quantity"].value == "2"
    assert fields["lines.1.unit_price"].value == "10"
    assert fields["lines.1.item_code"].value == "IT1"
    if missing:
        assert fields["header.tax"].value is None
    else:
        assert fields["header.tax"].value == "0"


@pytest.mark.parametrize(
    "change",
    [
        "wrong-field",
        "wrong-line",
        "invented-document",
        "changed-text",
        "partial-number",
        "missing-citation",
    ],
)
def test_invalid_support(change):
    req = ExtractionRequest.model_validate_json(
        (EXAMPLES / "five-missing-tax-request.json").read_bytes()
    )
    doc = req.documents[0]
    parsed = parse_pdf((EXAMPLES / "five-missing-tax.pdf").read_bytes())
    p = scripted(doc, parsed)
    fields = list(p.fields)
    i = next(i for i, f in enumerate(fields) if f.field_path == "lines.1.quantity")
    f = fields[i]
    ref = f.references[0]
    if change in {"wrong-field", "wrong-line"}:
        path = "header.invoice_date" if change == "wrong-field" else "lines.2.quantity"
        other = next(x for x in fields if x.field_path == path)
        fields[i] = f.model_copy(
            update={"references": other.references, "raw": other.raw}
        )
    elif change == "invented-document":
        fields[i] = f.model_copy(
            update={
                "references": (
                    ref.model_copy(
                        update={"document_id": "00000000-0000-0000-0000-000000000000"}
                    ),
                )
            }
        )
    elif change == "changed-text":
        fields[i] = f.model_copy(update={"raw": "200"})
    elif change == "partial-number":
        i = next(
            i for i, f in enumerate(fields) if f.field_path == "lines.1.unit_price"
        )
        f = fields[i]
        ref = f.references[0]
        fields[i] = f.model_copy(
            update={
                "raw": "1",
                "references": (
                    ref.model_copy(
                        update={
                            "text_raw": "1",
                            "location": ref.location.model_copy(update={"end": 1}),
                        }
                    ),
                ),
            }
        )
    else:
        fields[i] = f.model_copy(update={"references": ()})
    with pytest.raises(ValueError):
        verify_proposal(Proposal(fields=tuple(fields)), doc, parsed)


def simple_pdf(*, pages=1, rotate=False, image=False):
    b = io.BytesIO()
    c = canvas.Canvas(b)
    for _ in range(pages):
        if rotate:
            c.setPageRotation(90)
        c.drawString(30, 700, "Unrecognized layout")
        if image:
            from PIL import Image
            from reportlab.lib.utils import ImageReader

            c.drawImage(ImageReader(Image.new("RGB", (2, 2))), 50, 50)
        c.showPage()
    c.save()
    return b.getvalue()


@pytest.mark.parametrize(
    "data",
    [
        lambda: simple_pdf(pages=2),
        lambda: simple_pdf(rotate=True),
        lambda: simple_pdf(image=True),
        lambda: simple_pdf(),
    ],
)
def test_unsupported_shapes(data):
    with pytest.raises(ValueError, match="unsupported_layout"):
        parse_pdf(data())


def test_six_line_limit():
    # Add a sixth physical row by modifying the authored uncompressed PDF stream.
    data = (EXAMPLES / "five-missing-tax.pdf").read_bytes()
    from reportlab.pdfgen import canvas

    # Re-render through the public PDF canvas with a six-line table grammar.
    b = io.BytesIO()
    c = canvas.Canvas(b)
    for x, text in [
        (54, "Line"),
        (90, "PO Line"),
        (140, "Item"),
        (282, "Qty"),
        (315, "Unit"),
        (400, "Unit Price"),
        (520, "Amount"),
    ]:
        c.drawString(x, 600, text)
    c.drawString(54, 740, "Invoice No: INV-1")
    for n in range(6):
        c.drawString(54, 580 - n * 16, f"{n + 1} 1 IT1 2 EA 10 20")
    c.drawString(400, 400, "Total 120")
    c.save()
    with pytest.raises(ValueError, match="unsupported_layout"):
        parse_pdf(b.getvalue())
    assert data.startswith(b"%PDF")


def test_host_parser_fails_explicitly():
    if sys.platform != "linux":
        with pytest.raises(ValueError, match="parser_platform_unsupported"):
            asyncio.run(parse(b"data", 1))


def test_formatted_amount_and_multiline_address_source_fragments():
    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=(612, 792))
    c.setFont("Helvetica", 10)
    c.drawString(54, 720, "INVOICE")
    c.drawString(54, 696, "Synthetic Supply")
    c.drawString(54, 681, "12 Test Way")
    c.drawString(54, 668, "Unit 3")
    for i, (label, value) in enumerate(
        [
            ("Invoice No:", "INV-1"),
            ("Invoice Date:", "2026-10-01"),
            ("PO Number:", "PO-1"),
            ("Supplier ID:", "SUP-1"),
            ("Currency:", "USD"),
        ]
    ):
        c.drawString(54, 645 - i * 15, label)
        c.drawString(150, 645 - i * 15, value)
    for label, x, right in [
        ("Line", 54, False),
        ("PO Line", 90, False),
        ("Item", 140, False),
        ("Qty", 300, True),
        ("Unit", 315, False),
        ("Unit Price", 440, True),
        ("Amount", 558, True),
    ]:
        (c.drawRightString if right else c.drawString)(x, 540, label)
    for value, x, right in [
        ("1", 54, False),
        ("1", 90, False),
        ("IT1", 140, False),
        ("40", 300, True),
        ("EA", 315, False),
        ("100.00", 440, True),
        ("$4,000.00", 558, True),
    ]:
        (c.drawRightString if right else c.drawString)(x, 520, value)
    for i, (label, value) in enumerate(
        [
            ("Subtotal", "$4,000.00"),
            ("Tax", "0.00"),
            ("Shipping", "0.00"),
            ("Discount", "0.00"),
            ("Total", "$4,000.00"),
        ]
    ):
        c.drawString(400, 430 - i * 15, label)
        c.drawRightString(558, 430 - i * 15, value)
    c.save()
    data = out.getvalue()
    result = ExtractionRunner(Scripted(), parser=local_parser)(request(data, "pdf"))
    fields = {f.field_path: f for f in result.fields}
    assert fields["header.invoice_total"].value == "4000"
    assert fields["header.invoice_total"].original.raw == "$4,000.00"
    address = fields["header.remit_to_address"]
    assert address.value == "12 Test Way Unit 3"
    assert [r.text_raw for r in address.original.references] == [
        "12",
        "Test",
        "Way",
        "Unit",
        "3",
    ]
