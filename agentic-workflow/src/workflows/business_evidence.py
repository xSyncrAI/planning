"""Finite in-memory evidence access for the normalized CSV sample only."""

import csv
import hashlib
import io

from src.contracts.business import BusinessRequest


def resolve(request: BusinessRequest) -> None:
    documents = {}
    record_count = 0
    for doc in request.documents:
        if hashlib.sha256(doc.content.encode("utf-8")).hexdigest() != doc.content_hash:
            raise ValueError("Evidence hash mismatch")
        rows = list(csv.reader(io.StringIO(doc.content, newline=""), strict=True))
        if not rows or len(set(rows[0])) != len(rows[0]) or not all(rows[0]):
            raise ValueError("Invalid header")
        record_count += len(rows) - 1
        if record_count > 1000:
            raise ValueError("Too many records")
        if any(len(row) != len(rows[0]) for row in rows[1:]):
            raise ValueError("Invalid row width")
        if any(len(cell) > 4096 for row in rows for cell in row):
            raise ValueError("Field too large")
        documents[doc.document_id] = (doc, rows)
    record_ids = {}
    record_keys = {}
    for source in request.sources:
        if source.document_id not in documents:
            raise ValueError("Unauthorized source")
        doc, rows = documents[source.document_id]
        if (source.occurrence_id, source.content_hash) != (
            doc.occurrence_id,
            doc.content_hash,
        ):
            raise ValueError("Source identity mismatch")
        loc = source.location
        if loc.record > len(rows) or loc.column not in rows[0]:
            raise ValueError("Unknown cell")
        if rows[loc.record - 1][rows[0].index(loc.column)] != source.text_raw:
            raise ValueError("Cited text mismatch")
        key = (source.document_id, loc.record)
        identity = (source.source_record_id, source.source_record_key)
        if key in record_ids and record_ids[key] != identity:
            raise ValueError("Inconsistent record identity")
        if identity in record_keys and record_keys[identity] != key:
            raise ValueError("Reused record identity")
        record_ids[key] = identity
        record_keys[identity] = key
