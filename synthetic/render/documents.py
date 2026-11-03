"""Document bytes: PDFs through ReportLab in invariant mode; EML and TXT assembled directly (R6, R7)."""

import io

from reportlab import rl_config
from reportlab.pdfgen import canvas

from synthetic.render import RENDERER_VERSION
from synthetic.render.layout import PAGE_HEIGHT, PAGE_WIDTH

PRODUCER = f"Document renderer {RENDERER_VERSION}"
EML_HEADER_ORDER = ("From", "To", "Date", "Subject", "Message-ID")
MAX_HEADER_LINE = 78


class DocumentError(ValueError):
    pass


def pdf_bytes(placements, title):
    """One-page US Letter PDF with a text layer, fixed metadata and uncompressed content."""
    rl_config.invariant = 1
    buffer = io.BytesIO()
    page = canvas.Canvas(
        buffer,
        pagesize=(float(PAGE_WIDTH), float(PAGE_HEIGHT)),
        invariant=1,
        pageCompression=0,
    )
    page.setTitle(title)
    page.setAuthor("")
    page.setSubject("")
    page.setKeywords("")
    page.setCreator(PRODUCER)
    page.setProducer(PRODUCER)
    for placement in placements:
        page.setFont(placement.font, placement.size)
        page.drawString(float(placement.x0), float(PAGE_HEIGHT - placement.baseline), placement.text)
    page.showPage()
    page.save()
    return buffer.getvalue()


def _ascii(value, where):
    if not all(32 <= ord(c) < 127 for c in value):
        raise DocumentError(f"{where} must be printable ASCII for 7bit transfer")
    return value


def eml_bytes(message):
    """RFC 5322 single-part text/plain UTF-8 message, CRLF line endings, unfolded headers."""
    headers = message["headers"]
    if set(headers) != set(EML_HEADER_ORDER):
        raise DocumentError(f"EML source headers {sorted(headers)} differ from {EML_HEADER_ORDER}")
    lines = [f"{name}: {_ascii(headers[name], name)}" for name in EML_HEADER_ORDER]
    lines += ["MIME-Version: 1.0", 'Content-Type: text/plain; charset="utf-8"', "Content-Transfer-Encoding: 7bit"]
    for line in lines:
        if len(line) > MAX_HEADER_LINE:
            raise DocumentError(f"header line longer than {MAX_HEADER_LINE} characters would need folding")
    body = _ascii(message["body"], "body")
    if "\r" in body or "\n" in body:
        raise DocumentError("EML source bodies are single paragraphs in v0.1")
    return ("\r\n".join(lines) + "\r\n\r\n" + body + "\r\n").encode("ascii")


def txt_bytes(message):
    """FC01 control: email-like header lines, a blank line and the body; UTF-8 with LF endings."""
    headers = message["headers"]
    lines = [f"{name}: {headers[name]}" for name in EML_HEADER_ORDER if name in headers]
    return ("\n".join(lines) + "\n\n" + message["body"] + "\n").encode("utf-8")


def canonical_eml_body(data):
    """Decoded body with CRLF and lone CR converted to LF (contract §9, 008 2.0.0)."""
    text = data.decode("ascii")
    _, _, body = text.partition("\r\n\r\n")
    return body.replace("\r\n", "\n").replace("\r", "\n")


def eml_header_values(data):
    text = data.decode("ascii")
    head, _, _ = text.partition("\r\n\r\n")
    return [tuple(line.split(": ", 1)) for line in head.split("\r\n")]
