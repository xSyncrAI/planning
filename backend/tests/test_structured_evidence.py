"""Adapter acceptance probes synthetic raw values, structure and source locations."""

import csv
import io

import pytest

from src.structured_evidence import SCHEMAS, AdapterFailure, field_value, records


def document(kind, rows):
    out = io.StringIO(newline="")
    writer = csv.writer(out)
    writer.writerow(SCHEMAS[kind])
    for row in rows:
        writer.writerow([row.get(k, "") for k in SCHEMAS[kind]])
    return out.getvalue().encode()


@pytest.mark.parametrize("kind", SCHEMAS)
def test_each_mapping_retains_all_cells(kind):
    row = dict(
        source_invoice_record_id="source 1",
        line_number="1",
        supplier_id="S1",
        supplier_name="Synthetic supplier",
        po_number="P1",
        po_line_number="1",
        receipt_id="R1",
        receipt_line_id="1",
    )
    output = list(records(document(kind, [row]), "csv"))
    source = output[-1]
    assert source["record"] == 2
    assert source["fields"] == {k: row.get(k, "") for k in SCHEMAS[kind]}
    assert len(source["references"]) == len(SCHEMAS[kind])
    for ref in source["references"]:
        assert ref["text_raw"] == source["fields"][ref["location"]["column"]]


@pytest.mark.parametrize(
    "header",
    [
        b"a,a\n1,2\n",
        b"supplier_name,supplier_id,email_domain,remit_to_address\nN,S,,\n",
        b"\xef\xbb\xbfsupplier_id,supplier_name,email_domain,remit_to_address\nS,N,,\n",
        b"supplier_id,supplier_name,email_domain,remit_to_address\n",
        b"supplier_id,supplier_name,email_domain,remit_to_address\nS,N,\n",
    ],
)
def test_mapping_failure_never_returns_partial_result(header):
    with pytest.raises(AdapterFailure, match="invalid_mapping"):
        list(records(header, "csv"))


@pytest.mark.parametrize(
    "field,raw,value,classification,codes",
    [
        ("quantity", "40.0000", "40", "present", []),
        ("quantity", "40.0001", None, "excess_precision", ["excess_precision"]),
        ("quantity", "1e3", None, "malformed", ["malformed_value"]),
        ("quantity", "007", None, "malformed", ["malformed_value"]),
        ("quantity", " 4", None, "malformed", ["malformed_value"]),
        ("tax", "", None, "missing", []),
        ("tax", "-0.00", "0", "present", []),
        (
            "line_amount",
            "-10000000000000000.00",
            None,
            "out_of_range",
            ["out_of_range", "unsupported_negative_amount"],
        ),
        ("quantity", "1000000000000", None, "out_of_range", ["out_of_range"]),
        ("line_number", "2147483647", 2147483647, "present", []),
        ("line_number", "2147483648", None, "out_of_range", ["out_of_range"]),
        ("line_number", "0", None, "malformed", ["malformed_value"]),
        ("invoice_date", "2026-02-30", None, "malformed", ["malformed_value"]),
        ("invoice_number", "a" * 256, "a" * 256, "present", []),
        (
            "invoice_number",
            "a" * 256 + " ",
            None,
            "malformed",
            ["malformed_value", "out_of_range"],
        ),
        ("supplier_name", "a" * 4097, None, "out_of_range", ["out_of_range"]),
        ("source_invoice_record_id", " source 1 ", " source 1 ", "present", []),
    ],
)
def test_exact_classification(field, raw, value, classification, codes):
    assert field_value(field, raw) == (value, classification, codes)


def test_multiline_cells_are_single_records_without_trimming():
    data = document(
        "supplier",
        [
            dict(supplier_id="S1", supplier_name=' A "supplier"\nName '),
            dict(supplier_id="S2", supplier_name="Next"),
        ],
    )
    output = list(records(data, "csv"))
    assert [r["record"] for r in output] == [2, 3]
    assert output[0]["references"][1]["text_raw"] == ' A "supplier"\nName '
    assert '""supplier""' in output[0]["raw"]


def test_header_conflict_repeated_line_and_invalid_group():
    a = dict(
        source_invoice_record_id="same", invoice_date="2026-11-01", line_number="1"
    )
    b = dict(a, invoice_date="2026-11-02")
    result = list(records(document("invoice", [a, b, dict(line_number="1")]), "csv"))
    group, *rows = result
    assert group["values"]["invoice_date"] is None
    assert [row["group"] for row in rows] == ["same", "same", None]
    for row in rows[:2]:
        assert {f["code"] for f in row["findings"]} >= {
            "record_structure_conflict",
            "repeated_line_number",
        }
    assert any(f["code"] == "missing_structural_field" for f in rows[2]["findings"])


def test_reference_conflict_keeps_both_interpretations():
    result = list(
        records(
            document(
                "receipt",
                [
                    dict(receipt_id="R1", receipt_line_id="1", received_quantity="30"),
                    dict(receipt_id="R1", receipt_line_id="1", received_quantity="35"),
                ],
            ),
            "csv",
        )
    )
    assert [r["values"]["received_quantity"] for r in result] == ["30", "35"]
    assert all(
        any(f["code"] == "reference_key_conflict" for f in r["findings"])
        for r in result
    )


def test_equivalent_header_amounts_are_not_structure_conflicts():
    base = dict(source_invoice_record_id="same", line_number="1", tax="0.00")
    output = list(
        records(
            document("invoice", [base, dict(base, line_number="2", tax="0")]), "csv"
        )
    )
    assert output[0]["values"]["tax"] == "0"
    assert not any(
        f["code"] == "record_structure_conflict"
        for row in output
        for f in row["findings"]
    )


@pytest.mark.parametrize(
    "sender",
    ["not an address", "one@example.test, two@example.test", "fóo@example.test"],
)
def test_malformed_sender_keeps_body_and_original_header(sender):
    raw = (
        "From: " + sender + "\nContent-Type: text/plain; charset=utf-8\n\nEvidence body"
    ).encode()
    (result,) = records(raw, "eml")
    assert result["sender_address"] is None
    assert result["values"]["sender_raw"] == " " + sender
    assert result["values"]["body_canonical"] == "Evidence body"
    assert any(f["field_path"] == "sender_raw" for f in result["findings"])


def test_email_retains_raw_headers_body_and_codepoint_locations():
    data = (
        "From: Synthetic <billing@synthetic.example>\r\n"
        "Date: Sun, 08 Nov 2026 09:00:00 -0500\r\n"
        "Subject: Price\r\n\tupdate\r\n"
        "Content-Type: text/plain; charset=utf-8\r\n"
        "Content-Transfer-Encoding: 8bit\r\n\r\nCafé 😀\r\n$5\rnext"
    ).encode()
    (result,) = records(data, "eml")
    assert result["sender_address"] == "billing@synthetic.example"
    assert result["sent_at"] == "2026-11-08T14:00:00+00:00"
    assert result["values"]["subject_raw"] == " Price\r\n\tupdate"
    assert result["values"]["body_canonical"] == "Café 😀\n$5\nnext"
    for r in result["references"]:
        loc = r["location"]
        source = result["values"][r["field_path"]]
        assert source[loc["start"] : loc["end"]] == r["text_raw"]


def test_repeated_and_incomplete_metadata_never_invents_values():
    data = (
        b"Subject: a\nsubject: b\nDate: invalid\nContent-Type: text/plain\n\nSynthetic"
    )
    (result,) = records(data, "eml")
    assert result["values"]["subject_raw"] is None
    assert result["values"]["sender_raw"] is None
    assert result["sent_at"] is None
    assert {f["code"] for f in result["findings"]} == {
        "repeated_header",
        "malformed_value",
    }
    assert all(r["location"]["header_name"] != "Subject" for r in result["references"])


@pytest.mark.parametrize(
    "profile,reason", [("txt", "unsupported_layout"), ("pdf", "extraction_deferred")]
)
def test_explicit_nonadapters(profile, reason):
    with pytest.raises(AdapterFailure, match=reason):
        list(records(b"Synthetic", profile))
