"""Test-only helpers: independent parsing and arithmetic verification.

Nothing here decides a check result, exception or outcome; helpers only parse
files and recompute arithmetic to verify authored numbers.
"""

import csv
import io
import json
import re
from decimal import ROUND_HALF_UP, Decimal, localcontext
from pathlib import Path

from synthetic.build import Generator, load_catalogue

REPO = Path(__file__).resolve().parents[2]
MANIFEST = REPO / "docs/product/xSyncrAI-Fixture-Manifest-v0.1.md"
LEXICAL = re.compile(r"-?(0|[1-9][0-9]*)(\.[0-9]+)?")
SCALE = {"quantity": 3, "unit_price": 4, "line_amount": 2, "tax": 2, "shipping": 2, "discount": 2, "invoice_total": 2}
CAPACITY = {"quantity": Decimal(10) ** 12, "unit_price": Decimal(10) ** 12}

_CACHE = {}


def generate(seed=None, catalogue=None):
    """Generate a dataset; only the default (development seed, committed catalogue) is cached."""
    if seed is None and catalogue is None:
        if "default" not in _CACHE:
            _CACHE["default"] = Generator(load_catalogue()).generate()
        return _CACHE["default"]
    return Generator(catalogue or load_catalogue(), seed=seed).generate()


def as_json(files, path):
    return json.loads(files[path])


def parse_csv(data: bytes):
    return list(csv.reader(io.StringIO(data.decode("utf-8"), newline="")))


def dec(text):
    with localcontext() as context:
        context.prec = 80
        return Decimal(text)


def half_up(value):
    with localcontext() as context:
        context.prec = 80
        return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def classify_numeric(field, raw):
    """Independent contract §5.1–§5.5 lexical/scale/capacity classification."""
    if raw == "":
        return "missing"
    if not LEXICAL.fullmatch(raw):
        return "malformed"
    value = dec(raw)
    fraction = raw.partition(".")[2].rstrip("0")
    if len(fraction) > SCALE[field]:
        return "excess_precision"
    capacity = CAPACITY.get(field, Decimal(10) ** 16)
    if abs(value) >= capacity:
        return "out_of_range"
    return "present"


def manifest_table(heading, first_column):
    text = MANIFEST.read_text()
    lines = text.split(heading, 1)[1].splitlines()
    start = next(i for i, text_line in enumerate(lines) if text_line.startswith(f"| {first_column} |"))
    columns = [c.strip() for c in lines[start].strip("|").split("|")]
    rows = []
    for line in lines[start + 2 :]:
        if not line.startswith("|"):
            break
        rows.append(dict(zip(columns, [c.strip() for c in line.strip().strip("|").split("|")], strict=True)))
    return rows


def runtime_index(files):
    """Map (document_key, record_number) -> row dict by parsing runtime CSVs independently."""
    plan_map = as_json(files, "evaluation/plan-map.json")
    index = {}
    for batch in plan_map["batches"].values():
        for path, data in files.items():
            if not path.startswith(f"runtime/{batch['token']}/") or not path.endswith(".csv"):
                continue
            okey = path.split("/")[2]
            document = next(
                k
                for k, v in batch["documents"].items()
                if v.get("occurrence")
                and batch["occurrences"][v["occurrence"]]["occurrence_key"] == okey
                and v["file"] == path.split("/")[-1]
            )
            rows = parse_csv(data)
            header = rows[0]
            for number, row in enumerate(rows, start=1):
                index[(document, number)] = dict(zip(header, row, strict=True))
    return index
