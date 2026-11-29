"""Independent citation lookup in original operational bytes, never runtime provenance logic."""

import csv
import hashlib
import io
from email import policy
from email.parser import BytesParser

from synthetic.evaluation import EvaluationError


class SourceResolver:
    def __init__(self, documents):
        # Inputs: operational document key -> {data, sha256, media_type}.
        self.documents = documents
        for doc in documents.values():
            if hashlib.sha256(doc["data"]).hexdigest() != doc["sha256"]:
                raise EvaluationError("source_integrity_failed")

    def __call__(self, reference):
        key = reference.get("document_key")
        doc = self.documents.get(key)
        if doc is None:
            return None
        kind = reference.get("location_kind")
        try:
            if kind == "csv":
                rows = list(csv.reader(io.StringIO(doc["data"].decode("utf-8-sig"), newline="")))
                index = reference["record_number"]
                if type(index) is not int or index < 2:
                    return None
                column = reference["column_name"]
                if rows[0].count(column) != 1:
                    return None
                text = rows[index - 1][rows[0].index(column)]
            elif kind == "pdf":
                import pdfplumber

                page = reference["page"]
                if type(page) is not int or page < 1 or not reference.get("bbox"):
                    return None
                with pdfplumber.open(io.BytesIO(doc["data"])) as pdf:
                    text = pdf.pages[page - 1].crop(tuple(reference["bbox"]), strict=True).extract_text() or ""
                if reference.get("region_text") is not None:
                    if " ".join(text.split()) != " ".join(reference["region_text"].split()):
                        return None
                    start, end = reference["char_start"], reference["char_end"]
                    if (
                        type(start) is not int
                        or type(end) is not int
                        or not 0 <= start < end <= len(reference["region_text"])
                    ):
                        return None
                    text = reference["region_text"][start:end]
            elif kind in {"eml_header", "eml_body"}:
                message = BytesParser(policy=policy.default).parsebytes(doc["data"])
                if message.is_multipart():
                    return None
                if kind == "eml_header":
                    header = reference["header_name"]
                    values = message.get_all(header, [])
                    if len(values) != 1:
                        return None
                    text = str(values[0])
                else:
                    body = message.get_content().replace("\r\n", "\n").replace("\r", "\n")
                    start, end = reference["char_start"], reference["char_end"]
                    if type(start) is not int or type(end) is not int or not 0 <= start < end <= len(body):
                        return None
                    text = body[start:end]
            else:
                return None
        except (KeyError, IndexError, ValueError, UnicodeError):
            return None
        if "text" in reference and reference["text"] != text:
            return None
        return dict(document_key=key, text=text)
