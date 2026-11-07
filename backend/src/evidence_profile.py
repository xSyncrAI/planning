"""Restricted evidence-v1 structural profiles; executed only after scanning."""

import csv
import io
import re
from email import policy
from email.parser import BytesParser

from pypdf import PdfReader
from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject, StreamObject


class InvalidContent(Exception):
    def __init__(self, reason):
        self.reason = reason


def reject(reason):
    raise InvalidContent(reason)


def text_content(data):
    try:
        value = data.decode("utf-8-sig")
    except UnicodeError:
        reject("type_mismatch")
    if any((ord(c) < 32 or 127 <= ord(c) <= 159) and c not in "\t\r\n" for c in value):
        reject("type_mismatch")
    return value


def pdf_content(data):
    if not re.match(rb"%PDF-1\.[0-9]|%PDF-2\.0", data) or not data.rstrip().endswith(
        b"%%EOF"
    ):
        reject("type_mismatch")
    reader = PdfReader(
        io.BytesIO(data), strict=True, xref_stream_maximum_entries=100000
    )
    if reader.is_encrypted:
        reject("unsupported_content")
    if not 0 < len(reader.pages) <= 200:
        reject("validation_resource_limit")
    forbidden = {
        "/OpenAction",
        "/A",
        "/AA",
        "/JS",
        "/JavaScript",
        "/Launch",
        "/EmbeddedFiles",
        "/EF",
        "/RichMedia",
        "/XFA",
        "/URI",
        "/GoToR",
        "/SubmitForm",
        "/ImportData",
    }
    visited = set()
    expanded = 0

    def walk(obj):
        nonlocal expanded
        if isinstance(obj, IndirectObject):
            key = (obj.idnum, obj.generation)
            if key in visited:
                return
            visited.add(key)
            if len(visited) > 100000:
                reject("validation_resource_limit")
            obj = obj.get_object()
        if isinstance(obj, DictionaryObject):
            if (
                forbidden.intersection(obj)
                or obj.get("/Type") in ("/Filespec", "/Action", "/EmbeddedFile")
                or obj.get("/S") in forbidden
            ):
                reject("unsafe_content")
            if isinstance(obj, StreamObject):
                expanded += len(obj.get_data())
                if expanded > 50_000_000:
                    reject("validation_resource_limit")
            for value in obj.values():
                walk(value)
        elif isinstance(obj, ArrayObject):
            for value in obj:
                walk(value)

    # Include unreferenced objects, not only the page/catalog reachable graph.
    for generation, entries in reader.xref.items():
        for number in entries:
            if number:
                walk(IndirectObject(number, generation, reader))
    for number in reader.xref_objStm:
        walk(IndirectObject(number, 0, reader))
    walk(reader.trailer)


def validate(data, profile):
    if not data:
        reject("empty_file")
    if profile == "pdf":
        try:
            pdf_content(data)
        except InvalidContent:
            raise
        except (MemoryError, RecursionError):
            reject("validation_resource_limit")
        except Exception:
            reject("malformed_content")
        return
    if data.startswith(
        (
            b"%PDF-",
            b"PK\x03\x04",
            b"MZ",
            b"\x7fELF",
            b"\x1f\x8b",
            b"\xcf\xfa\xed\xfe",
            b"\xfe\xed\xfa\xcf",
        )
    ):
        reject("type_mismatch")
    value = text_content(data)
    if profile == "txt":
        return
    if profile == "csv":
        csv.field_size_limit(65536)
        try:
            for number, row in enumerate(
                csv.reader(io.StringIO(value, newline=""), strict=True), 1
            ):
                if (
                    number > 100000
                    or len(row) > 256
                    or any(len(cell.encode("utf-8")) > 65536 for cell in row)
                ):
                    reject("validation_resource_limit")
        except csv.Error as exc:
            reject(
                "validation_resource_limit"
                if "field larger than field limit" in str(exc)
                else "malformed_content"
            )
        return
    if profile == "eml":
        headers, separator, _ = data.replace(b"\r\n", b"\n").partition(b"\n\n")
        if (
            not separator
            or len(headers) > 65536
            or any(len(line) > 8192 for line in headers.split(b"\n"))
        ):
            reject("malformed_content")
        message = BytesParser(policy=policy.default).parsebytes(data)
        if not message.keys() or any(part.defects for part in message.walk()):
            reject("malformed_content")
        if (
            message.is_multipart()
            or message.get_content_type() != "text/plain"
            or message.get_content_disposition() is not None
            or message.get_filename() is not None
        ):
            reject("unsupported_content")
        for name in (
            "Content-Type",
            "Content-Transfer-Encoding",
            "Content-Disposition",
            "MIME-Version",
        ):
            if len(message.get_all(name, [])) > 1:
                reject("malformed_content")
        if message.get_content_charset("utf-8").lower() not in ("utf-8", "us-ascii"):
            reject("unsupported_content")
        if message.get("Content-Transfer-Encoding", "7bit").lower() not in (
            "7bit",
            "8bit",
        ):
            reject("unsupported_content")
        text_content(message.get_payload(decode=True) or b"")
        return
    reject("type_mismatch")
