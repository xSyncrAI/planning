import json

import pytest
from pydantic import ValidationError

from src.contracts.extraction import ExtractionRequest, ExtractionResult
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_evidence import resolve
from tests.extraction.helpers import HEADER, LINE, csv_data, document, request


def test_valid_normalized_snapshot():
    req = request()
    result = ExtractionRunner()(req)
    assert result.identity == req.identity
    assert len(result.fields) == 19 and not result.attempts
    assert result.blockers == () and result.production_eligible is False
    assert (
        next(f.value for f in result.fields if f.field_path.endswith(".unit_price"))
        == "10"
    )
    assert ExtractionResult.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    "mutate",
    [
        lambda d: d.update(expected_fields={"tax": "0"}),
        lambda d: d["documents"].append(d["documents"][0]),
        lambda d: d["documents"][0].update(
            organization_id="00000000-0000-0000-0000-000000000000"
        ),
        lambda d: d["documents"][0]["records"][0].update(expected_provenance=[]),
    ],
)
def test_closed_schema(mutate):
    data = request().model_dump(mode="json")
    mutate(data)
    with pytest.raises(ValidationError):
        ExtractionRequest.model_validate_json(json.dumps(data))


def test_hash_and_normalized_tampering():
    for mutate in [
        lambda d: d["documents"][0].update(content="changed"),
        lambda d: d["documents"][0]["records"][0]["values"].update(quantity="200"),
        lambda d: d.update(invoice_group="WRONG"),
        lambda d: d["documents"][0]["records"][0]["references"][0].update(
            text_raw="invented"
        ),
    ]:
        data = request().model_dump(mode="json")
        mutate(data)
        with pytest.raises(ValueError):
            resolve(ExtractionRequest.model_validate_json(json.dumps(data)))


def test_multiline_csv_header_conflict():
    req = request(
        csv_data(
            [
                {**HEADER, **LINE, "remit_to_address": "12 Test\nWay"},
                {**HEADER, **LINE, "line_number": "2", "invoice_date": "2026-10-02"},
            ]
        )
    )
    result = ExtractionRunner()(req)
    assert len(result.fields) == 38
    dates = [f for f in result.fields if f.field_path.endswith(".invoice_date")]
    assert len(dates) == 2 and all(f.value is None for f in dates)
    assert any("record_structure_conflict" in b for b in result.blockers)
    assert (
        next(
            r
            for r in req.documents[0].records[0].references
            if r.location.column == "remit_to_address"
        ).text_raw
        == "12 Test\nWay"
    )


def test_email_spans_repeated_headers_and_metadata():
    data = (
        "From: billing@example.test\r\nDate: Tue, 22 Sep 2026 09:14:00 "
        "-0400\r\nSubject: first\r\nSubject: second\r\nContent-Type: text/p"
        "lain; charset=utf-8\r\n\r\nCafé\r\nPrice $105.00.\r"
    ).encode()
    doc = document(data, "eml", "email")
    req = request().model_copy(update={"documents": (*request().documents, doc)})
    resolve(req)
    row = doc.records[0]
    assert row.values["body_canonical"] == "Café\nPrice $105.00.\n"
    assert row.values["sender_address"] == "billing@example.test"
    assert row.values["sent_at"] == "2026-09-22T13:14:00+00:00"
    assert row.classifications["subject_raw"] == "ambiguous"
    assert not any(r.location.header_name == "Subject" for r in row.references)
    assert row.references[-1].location.end == len("Café\nPrice $105.00.\n")
    result = ExtractionRunner()(req)
    assert result.supporting_records == (row,)


def test_backend_normalization_golden():
    import base64
    from pathlib import Path

    from src.workflows.extraction_evidence import csv_rows, email_record

    golden = json.loads(
        Path(__file__).with_name("golden-normalization.json").read_text()
    )
    for case in golden["cases"]:
        data = base64.b64decode(case["source"])
        if case["profile"] == "csv":
            actual = csv_rows(data)
            expected = [r for r in case["backend_records"] if r["type"] == "row"]
            for a, e in zip(actual, expected, strict=True):
                for k in (
                    "kind",
                    "record",
                    "group",
                    "fields",
                    "values",
                    "classifications",
                    "findings",
                ):
                    assert a[k] == e[k]
        else:
            actual, refs = email_record(data)
            expected = case["backend_records"][0]
            for k in ("headers_raw", "classifications", "findings"):
                assert actual[k] == expected[k]
            for k, v in expected["values"].items():
                assert actual["values"][k] == v
            assert actual["values"]["sender_address"] == expected["sender_address"]
            assert actual["values"]["sent_at"] == expected["sent_at"]
            for (loc, text), ref in zip(refs, expected["references"], strict=True):
                assert text == ref["text_raw"]
                assert loc.model_dump(exclude_none=True) == {
                    k: v for k, v in ref["location"].items() if v is not None
                }


def test_equivalent_reference_values_do_not_create_conflict():
    from src.workflows.extraction_evidence import csv_rows

    raw = (
        "po_number,supplier_id,po_date,currency,po_line_number,item_code,description,ordered_quantity,unit,unit_price\n"
        "PO-1,SUP-1,2026-10-01,USD,1,IT1,Item,40,EA,10\n"
        "PO-1,SUP-1,2026-10-01,USD,1,IT1,Item,40.000,EA,10.0000\n"
    ).encode()
    rows = csv_rows(raw)
    assert not any(
        f["code"] == "reference_key_conflict" for r in rows for f in r["findings"]
    )
