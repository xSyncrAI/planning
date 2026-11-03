"""Canonical CSV and JSON encodings (design D6)."""

import csv
import io
import json


def csv_bytes(header, rows) -> bytes:
    """UTF-8 without BOM, comma, minimal RFC 4180 quoting, CRLF record endings."""
    buffer = io.StringIO(newline="")
    writer = csv.writer(buffer, lineterminator="\r\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerow(header)
    for row in rows:
        if len(row) != len(header):
            raise ValueError("CSV row does not match header width")
        writer.writerow(["" if cell is None else cell for cell in row])
    return buffer.getvalue().encode("utf-8")


def _reject_floats(value, path="$"):
    if isinstance(value, float):
        raise TypeError(f"Float at {path}; decimals must be strings")
    if isinstance(value, dict):
        for key, item in value.items():
            if not isinstance(key, str):
                raise TypeError(f"Non-string key at {path}")
            _reject_floats(item, f"{path}.{key}")
    elif isinstance(value, (list, tuple)):
        for index, item in enumerate(value):
            _reject_floats(item, f"{path}[{index}]")


def json_bytes(value) -> bytes:
    """Sorted keys, two-space indent, UTF-8, trailing LF; no floats."""
    _reject_floats(value)
    return (json.dumps(value, sort_keys=True, indent=2, ensure_ascii=False) + "\n").encode()


def load_json(path):
    """Load JSON, refusing floats so catalogue decimals stay exact strings."""

    def refuse(text):
        raise ValueError(f"Float literal {text} in {path}; use a decimal string")

    with open(path, encoding="utf-8") as handle:
        return json.load(handle, parse_float=refuse, parse_constant=refuse)
