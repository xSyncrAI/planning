"""Independent verification of rendered output (design R11, R12, R14).

pdfplumber (pdfminer.six) reads the text layer and pypdfium2 rasterizes pages; neither is the
writer. CSV and EML targets are resolved by the 008 2.0.0 citation checker in the backend
environment through a subprocess, so neither package imports the other.
"""

import io
import json
import re
import subprocess
from pathlib import Path

import pdfplumber
import pypdfium2

from synthetic.render.documents import PRODUCER
from synthetic.render.layout import LAYOUTS, PRINTABLE

REPO = Path(__file__).resolve().parents[2]
BACKEND_PYTHON = REPO / "backend" / ".venv" / "bin" / "python"
# Calibrated against pdfplumber 0.11.10 over all 325 targets: x edges exact; tops 0.675-0.825 pt higher
# (pdfminer uses the em box: descent + size); bottoms exact. Changing them needs review.
TOLERANCE_X = 0.5
TOLERANCE_Y = 1.0
FIXED_DATE = "D:20000101000000+00'00'"
RASTER_SCALE = 2  # 144 dpi
INK = 160
MARGIN = 36


class CheckError(AssertionError):
    pass


def _chars(page, box):
    x0, top, x1, bottom = box
    return sorted(
        (
            c
            for c in page.chars
            if x0 - TOLERANCE_X <= (c["x0"] + c["x1"]) / 2 <= x1 + TOLERANCE_X
            and top - TOLERANCE_Y <= (c["top"] + c["bottom"]) / 2 <= bottom + TOLERANCE_Y
        ),
        key=lambda c: c["x0"],
    )


def pdf_problems(data, document_targets, expected_title):
    """Semantic checks of one PDF; returns a list of problems (empty when it conforms)."""
    problems = []
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        meta = pdf.metadata
        if meta.get("Title") != expected_title:
            problems.append(f"title {meta.get('Title')!r}")
        for key in ("Producer", "Creator"):
            if meta.get(key) != PRODUCER:
                problems.append(f"{key} {meta.get(key)!r}")
        for key in ("Author", "Subject", "Keywords"):
            if meta.get(key) not in ("", None):
                problems.append(f"{key} is not empty")
        for key in ("CreationDate", "ModDate"):
            if meta.get(key) != FIXED_DATE:
                problems.append(f"{key} {meta.get(key)!r}")
        if len(pdf.pages) != 1:
            return problems + [f"{len(pdf.pages)} pages"]
        page = pdf.pages[0]
        if (round(page.width), round(page.height)) != (612, 792):
            problems.append("page is not US Letter")
        if page.images:
            problems.append("page contains images")
        if (page.page_obj.attrs.get("Rotate") or 0) != 0:
            problems.append("page is rotated")
        text = "".join(c["text"] for c in page.chars)
        if not set(text) <= PRINTABLE:
            problems.append("text outside printable ASCII")
        for name, target in iter_pdf_targets(document_targets):
            chars = _chars(page, target["bboxes"][0])
            found = "".join(c["text"] for c in chars)
            if found != target["text_raw"]:
                problems.append(f"{name}: text layer has {found!r}, expected {target['text_raw']!r}")
                continue
            x0, top, x1, bottom = target["bboxes"][0]
            edges = (
                min(c["x0"] for c in chars) - x0,
                max(c["x1"] for c in chars) - x1,
                min(c["top"] for c in chars) - top,
                max(c["bottom"] for c in chars) - bottom,
            )
            if abs(edges[0]) > TOLERANCE_X or abs(edges[1]) > TOLERANCE_X:
                problems.append(f"{name}: horizontal box error {edges[:2]}")
            if abs(edges[2]) > TOLERANCE_Y or abs(edges[3]) > TOLERANCE_Y:
                problems.append(f"{name}: vertical box error {edges[2:]}")
        problems += _omission_problems(page, document_targets, text)
    return problems


def iter_pdf_targets(document_targets):
    for field, target in document_targets.get("header", {}).items():
        if target != "absent":
            yield f"header.{field}", target
    for row, line in enumerate(document_targets.get("lines", [])):
        for field, target in line.items():
            if target != "absent":
                yield f"line{row}.{field}", target
    for index, target in enumerate(document_targets.get("evidence", [])):
        yield f"evidence{index}", target


def _omission_problems(page, document_targets, text):
    """An omitted header field prints neither label nor value; an omitted line field leaves an empty cell."""
    layout = document_targets.get("layout")
    if layout is None:
        return []
    spec = LAYOUTS[layout]
    problems = []
    for label, field in spec["header"]["rows"]:
        if document_targets["header"][field] == "absent" and label in text:
            problems.append(f"omitted {field} still prints its label {label!r}")
    table = spec["table"]
    for row, line in enumerate(document_targets["lines"]):
        baseline = table["first"] + row * table["step"]
        for _label, field, _x, _align, region in table["columns"]:
            if field in line and line[field] == "absent":
                cell = (region[0], baseline - table["size"], region[1], baseline + 3)
                if [c for c in page.chars if c["text"].strip() and _within(c, cell)]:
                    problems.append(f"omitted line {row} {field} cell is not empty")
    return problems


def _within(char, cell):
    x0, top, x1, bottom = cell
    return x0 <= char["x0"] and char["x1"] <= x1 and top <= char["top"] and char["bottom"] <= bottom


# ----- raster checks (design R12) ---------------------------------------------------------------------
def rasterize(data):
    pdf = pypdfium2.PdfDocument(data)
    try:
        page = pdf[0]
        image = page.render(scale=RASTER_SCALE).to_pil().convert("L")
        page.close()
        return image
    finally:
        pdf.close()


def raster_problems(data, document_targets):
    image = rasterize(data)
    width, height = image.size
    pixels = image.load()
    problems = []
    for name, target in iter_pdf_targets(document_targets):
        x0, top, x1, bottom = (v * RASTER_SCALE for v in target["bboxes"][0])
        x0, top = max(int(x0 - RASTER_SCALE), 0), max(int(top - RASTER_SCALE), 0)
        x1, bottom = min(int(x1 + RASTER_SCALE) + 1, width), min(int(bottom + RASTER_SCALE) + 1, height)
        if not any(pixels[x, y] < INK for x in range(x0, x1) for y in range(top, bottom)):
            problems.append(f"{name}: no ink inside its box")
    band = MARGIN * RASTER_SCALE
    for y in range(height):
        for x in range(width):
            if (x < band or x >= width - band or y < band or y >= height - band) and pixels[x, y] < INK:
                return problems + ["ink inside the page margin band"]
    return problems


# ----- leakage (design R14) ---------------------------------------------------------------------------
LEAK_PATTERNS = [
    r"\b(DC|DB|DF|AS|AT|FC|HB|HF|AQ)\d{1,2}\b",
    r"\b[EDF]\d{2}\b",
    r"\bP[12]\b",
    r"\bS1\b",
    r"auto_cleared|awaiting_review|human_resolved|pending_render|recovery_control",
    r"price_mismatch|possible_duplicate|missing_po|unable_to_evaluate",
    r"misread|faithful|injected|scenario|pdf_controlled|pdf_real|layout|expected",
    r"\bseed\b|seed_hex|seed_id",
]


def leak_problems(name, data, forbidden=()):
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1")
    if name.endswith(".pdf"):
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            text += "\n" + "".join(c["text"] for c in pdf.pages[0].chars) + "\n" + json.dumps(pdf.metadata)
    problems = [f"{name}: matches {p}" for p in LEAK_PATTERNS if re.search(p, text)]
    problems += [f"{name}: contains a forbidden value" for value in forbidden if value and value in text]
    return problems


# ----- 2.0.0 citation semantics (design R11) ----------------------------------------------------------
_BACKEND_SCRIPT = r"""
import json, sys
from src.contracts.check import citation_outcome
from src.contracts.foundation import EvidenceReference
cases = json.load(sys.stdin)
out = {}
for case in cases:
    if case["location"]["kind"] == "pdf":
        try:
            EvidenceReference.model_validate({
                "occurrence_id": "00000000-0000-4000-8000-000000000001",
                "document_id": "00000000-0000-4000-8000-000000000002",
                "source_record_id": None, "source_record_key": None, "source_identifier": None,
                "content_hash": "0" * 64, "location": case["location"],
                "text_raw": case["text_raw"], "text_normalized": case.get("text_normalized"),
            })
            out[case["name"]] = "valid_pdf_location"
        except ValueError as error:
            out[case["name"]] = "invalid_reference"
    else:
        out[case["name"]] = citation_outcome(case)
print(json.dumps(out))
"""


def run_backend_citations(cases):
    """Resolve citation cases with the 2.0.0 checker; returns {name: outcome}."""
    if not BACKEND_PYTHON.exists():
        raise CheckError(f"backend environment missing at {BACKEND_PYTHON}; citation validation cannot run")
    result = subprocess.run(
        [str(BACKEND_PYTHON), "-c", _BACKEND_SCRIPT],
        cwd=REPO / "backend",
        input=json.dumps(cases),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise CheckError(f"2.0.0 citation checker failed: {result.stderr.strip()}")
    return json.loads(result.stdout)
