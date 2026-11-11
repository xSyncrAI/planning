"""Bounded subprocess and streaming spool. No result before a complete verdict."""

import json
import os
import signal
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

from src.structured_evidence import HEADERS, SCHEMAS, AdapterFailure

CHILD = Path(__file__).with_name("normalization_child.py").resolve()
LIMIT = 128 * 1024 * 1024
LINE_LIMIT = 16 * 1024 * 1024
REASONS = {
    "invalid_mapping",
    "normalization_resource_limit",
    "unsupported_layout",
    "extraction_deferred",
}


def checked_item(item):
    if not isinstance(item, dict) or item.get("type") not in {"group", "row", "email"}:
        raise AdapterFailure("invalid_mapping")
    required = {
        "type",
        "kind",
        "group",
        "values",
        "classifications",
        "findings",
        "references",
    }
    if item["type"] != "group":
        required |= {"record", "raw", "fields"}
    if item["type"] == "email":
        required |= {"headers_raw", "sender_address", "sent_at"}
    if set(item) != required or item["kind"] not in {*SCHEMAS, "email"}:
        raise AdapterFailure("invalid_mapping")
    if item["group"] is not None and (
        not isinstance(item["group"], str) or not 1 <= len(item["group"]) <= 256
    ):
        raise AdapterFailure("invalid_mapping")
    if any(not isinstance(item[k], dict) for k in ("values", "classifications")) or any(
        not isinstance(item[k], list) for k in ("findings", "references")
    ):
        raise AdapterFailure("invalid_mapping")
    if any(
        value is not None and type(value) not in {str, int}
        for value in item["values"].values()
    ):
        raise AdapterFailure("invalid_mapping")
    if item["type"] == "group":
        if (
            item["kind"] not in HEADERS
            or set(item["values"]) != set(HEADERS[item["kind"]])
            or item["references"]
        ):
            raise AdapterFailure("invalid_mapping")
    if item["type"] != "group":
        if (
            type(item["record"]) is not int
            or not 2 <= item["record"] <= 100000
            or not isinstance(item["raw"], str)
            or not isinstance(item["fields"], dict)
        ):
            raise AdapterFailure("invalid_mapping")
        if any(
            not isinstance(k, str) or not isinstance(v, str)
            for k, v in item["fields"].items()
        ):
            raise AdapterFailure("invalid_mapping")
        if item["kind"] != "email" and (
            set(item["fields"]) != set(SCHEMAS[item["kind"]])
            or set(item["values"]) != set(item["fields"])
            or len(item["references"]) != len(item["fields"])
        ):
            raise AdapterFailure("invalid_mapping")
    if item["type"] == "email":
        if item["kind"] != "email" or not isinstance(item["headers_raw"], list):
            raise AdapterFailure("invalid_mapping")
        for header in item["headers_raw"]:
            if (
                not isinstance(header, dict)
                or set(header) != {"name", "value"}
                or any(not isinstance(v, str) for v in header.values())
            ):
                raise AdapterFailure("invalid_mapping")
    for f in item["findings"]:
        if (
            not isinstance(f, dict)
            or set(f) != {"field_path", "category", "code", "raw_value"}
            or f["category"] not in {"input", "structure", "unsupported"}
            or f["field_path"] not in {*item["values"], "record"}
            or (f["raw_value"] is not None and not isinstance(f["raw_value"], str))
        ):
            raise AdapterFailure("invalid_mapping")
    for r in item["references"]:
        if (
            not isinstance(r, dict)
            or set(r) != {"field_path", "location", "text_raw"}
            or not isinstance(r["text_raw"], str)
            or not isinstance(r["location"], dict)
            or r["field_path"] not in item["values"]
        ):
            raise AdapterFailure("invalid_mapping")
        loc = r["location"]
        if loc.get("kind") == "csv":
            if (
                set(loc) != {"kind", "record", "column"}
                or loc["record"] != item.get("record")
                or loc["column"] != r["field_path"]
                or r["text_raw"] != item.get("fields", {}).get(loc["column"])
            ):
                raise AdapterFailure("invalid_mapping")
        elif loc.get("kind") == "eml":
            if (
                item["type"] != "email"
                or set(loc) != {"kind", "part", "header_name", "start", "end"}
                or type(loc["start"]) is not int
                or type(loc["end"]) is not int
            ):
                raise AdapterFailure("invalid_mapping")
            if loc["part"] == "body" and loc["header_name"] is None:
                source = item["values"].get("body_canonical")
            elif loc["part"] == "header" and isinstance(loc["header_name"], str):
                matches = [
                    h["value"]
                    for h in item["headers_raw"]
                    if h["name"].lower() == loc["header_name"].lower()
                ]
                source = matches[0] if len(matches) == 1 else None
            else:
                source = None
            if (
                not isinstance(source, str)
                or not 0 <= loc["start"] <= loc["end"] <= len(source)
                or source[loc["start"] : loc["end"]] != r["text_raw"]
            ):
                raise AdapterFailure("invalid_mapping")
        else:
            raise AdapterFailure("invalid_mapping")
    return item


def items(spool):
    spool.seek(0)
    total, count = 0, 0
    while True:
        line = spool.readline(LINE_LIMIT + 1)
        if not line:
            raise AdapterFailure("normalization_resource_limit")
        total += len(line)
        if len(line) > LINE_LIMIT or total > LIMIT:
            raise AdapterFailure("normalization_resource_limit")
        try:
            item = json.loads(line)
        except (ValueError, UnicodeError):
            raise AdapterFailure("invalid_mapping") from None
        if isinstance(item, dict) and item.get("type") == "error":
            reason = item.get("reason")
            raise AdapterFailure(reason if reason in REASONS else "invalid_mapping")
        if isinstance(item, dict) and item.get("type") == "complete":
            if (
                set(item) != {"type", "items"}
                or item["items"] != count
                or spool.read(1)
            ):
                raise AdapterFailure("invalid_mapping")
            return
        count += 1
        if count > 200001:
            raise AdapterFailure("normalization_resource_limit")
        yield checked_item(item)


@contextmanager
def parse(stream, profile, timeout=30):
    if sys.platform != "linux":
        raise ValueError("Normalization requires Linux/Compose")
    if profile in {"pdf", "txt"}:
        raise AdapterFailure(
            "extraction_deferred" if profile == "pdf" else "unsupported_layout"
        )
    stream.seek(0)
    with tempfile.TemporaryFile() as spool:
        process = subprocess.Popen(
            [sys.executable, "-I", str(CHILD), profile],
            stdin=stream,
            stdout=spool,
            stderr=subprocess.DEVNULL,
            env={"LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"},
            cwd="/",
            close_fds=True,
            start_new_session=True,
        )
        try:
            try:
                process.wait(timeout=min(30, timeout))
            except subprocess.TimeoutExpired:
                raise AdapterFailure("normalization_resource_limit") from None
            if process.returncode or spool.tell() > LIMIT:
                raise AdapterFailure("normalization_resource_limit")
            # Validate complete output before any publication begins.
            for _ in items(spool):
                pass
            spool.seek(0)
            yield spool
        finally:
            try:
                if process.poll() is None:
                    try:
                        os.killpg(process.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass  # It exited between poll and kill; still reap it.
            finally:
                process.wait()
