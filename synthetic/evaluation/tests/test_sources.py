import hashlib

from synthetic.evaluation.sources import SourceResolver


def test_original_csv_text_and_wrong_locations_are_not_trusted():
    data = b'quantity,name\r\n10,"source value"\r\n'
    resolver = SourceResolver({"doc": dict(data=data, sha256=hashlib.sha256(data).hexdigest(), media_type="text/csv")})
    ref = dict(document_key="doc", location_kind="csv", record_number=2, column_name="quantity", text="10")
    assert resolver(ref) == dict(document_key="doc", text="10")
    for change in [
        dict(text="100"),
        dict(record_number=1),
        dict(record_number=99),
        dict(column_name="other"),
        dict(document_key="foreign"),
    ]:
        assert resolver({**ref, **change}) is None


def test_pdf_region_is_verified_against_original_before_span_resolution():
    import io

    import pdfplumber
    from reportlab.pdfgen.canvas import Canvas

    out = io.BytesIO()
    canvas = Canvas(out, pagesize=(200, 200))
    canvas.drawString(20, 100, "AB123")
    canvas.save()
    data = out.getvalue()
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        word = pdf.pages[0].extract_words()[0]
    box = [word[k] for k in ("x0", "top", "x1", "bottom")]
    resolver = SourceResolver(
        {"doc": dict(data=data, sha256=hashlib.sha256(data).hexdigest(), media_type="application/pdf")}
    )
    ref = dict(
        document_key="doc",
        location_kind="pdf",
        page=1,
        bbox=box,
        region_text="AB123",
        char_start=0,
        char_end=5,
        text="AB123",
    )
    assert resolver(ref)["text"] == "AB123"
    assert resolver({**ref, "region_text": "OTHER"}) is None
    assert resolver({**ref, "bbox": [0, 0, 10, 10]}) is None
    assert resolver({**ref, "char_end": 6}) is None
