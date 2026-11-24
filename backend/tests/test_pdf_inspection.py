"""PDF inspection keeps failures unknown and fences quote fragments by identity."""

import copy
import json
from pathlib import Path
from types import SimpleNamespace
from uuid import UUID

import pytest
from starlette.requests import Request

from src import pdf_inspection
from src.authorization import AccessDenied
from src.case_models import PdfExtractionPage

ROOT = Path(__file__).parent / "integration"


def fixture(monkeypatch, state="completed"):
    env = json.loads((ROOT / "pdf-clean-envelope.json").read_text())
    result = json.loads((ROOT / "pdf-clean-result.json").read_text())
    doc = next(d for d in env["documents"] if d["profile"] == "pdf")
    member = next(
        m
        for m in env["context"]["registry"]
        if m["source_record_id"] == doc["source_records"][0]["id"]
    )
    record = copy.deepcopy(result["extractions"][0])
    if state != "completed":
        record.update(state=state, failure_code="extraction_" + state, fields=[])
        record["calls"][0].update(
            outcome="timeout" if state == "transient_failed" else "indeterminate",
            returned_model=None,
            input_tokens=None,
            output_tokens=None,
        )
    snapshot = dict(
        record=record,
        preparation=doc["preparation"],
        document=doc,
        member=member,
        corrections=[],
        line_sources=env["line_sources"],
        configuration=env["request"]["configuration"],
        document_id=doc["document_id"],
        preparation_id=doc["normalization_id"],
        preparation_fingerprint=doc["preparation_fingerprint"],
        current=True,
        last_error=None,
    )
    row = dict(
        id=UUID(member["case_id"]),
        version=2,
        input_revision=1,
        accepted_result_id=UUID(result["request_id"]),
        processing="completed",
        pdf_snapshot=snapshot,
    )
    monkeypatch.setattr(pdf_inspection, "get_case", lambda *args: row)
    principal = SimpleNamespace(organization_id=UUID(env["request"]["organization_id"]))
    return row, principal


def request(query=""):
    return Request(
        dict(
            type="http", method="GET", path="/", headers=[], query_string=query.encode()
        )
    )


@pytest.mark.parametrize("state", ["transient_failed", "indeterminate"])
def test_retained_failed_dispatches_are_unknown_not_missing_or_zero(monkeypatch, state):
    row, principal = fixture(monkeypatch, state)
    page = PdfExtractionPage.model_validate(
        pdf_inspection.read(request("limit=25"), None, principal, row["id"])
    )
    assert page.metadata.state == state and page.metadata.input_tokens is None
    assert page.metadata.recorded_call_count == 1
    assert all(
        f.original_value is None
        and f.value is None
        and f.classification == "unknown"
        and f.method == "unavailable"
        for f in page.items
    )


def test_completed_absent_tax_is_missing_without_an_invented_value(monkeypatch):
    row, principal = fixture(monkeypatch)
    tax = next(
        f
        for f in row["pdf_snapshot"]["record"]["fields"]
        if f["field_path"] == "header.tax"
    )
    tax.update(raw=None, spans=[])
    page = PdfExtractionPage.model_validate(
        pdf_inspection.read(request("limit=25"), None, principal, row["id"])
    )
    field = next(f for f in page.items if f.field_path == "header.tax")
    assert (
        field.value is None
        and field.original_value is None
        and field.classification == "missing"
        and not field.citations
    )


def test_quote_cannot_rebind_to_a_new_case_version_or_record(monkeypatch):
    row, principal = fixture(monkeypatch)
    record = row["pdf_snapshot"]["record"]["id"]
    for query in ("", f"version=1&record={record}", f"version=2&record={row['id']}"):
        with pytest.raises(AccessDenied) as error:
            pdf_inspection.fragment(
                request(query), None, principal, row["id"], "header.invoice_number"
            )
        assert error.value.status == 409
    good = pdf_inspection.fragment(
        request(f"version=2&record={record}"),
        None,
        principal,
        row["id"],
        "header.invoice_number",
    )
    assert good["text"] == "INV-1"
