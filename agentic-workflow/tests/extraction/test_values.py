import pytest

from src.contracts.extraction import Correction, ExtractionRequest
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_values import validate
from tests.extraction.helpers import HEADER, LINE, csv_data, request, uid


@pytest.mark.parametrize(
    "name,raw,value,status,codes",
    [
        ("quantity", "40.0000", "40", "present", []),
        ("quantity", "40.0001", None, "excess_precision", ["excess_precision"]),
        ("unit_price", "33.33335", None, "excess_precision", ["excess_precision"]),
        ("tax", "", None, "missing", []),
        ("quantity", "1e3", None, "malformed", ["malformed_value"]),
        ("quantity", "007", None, "malformed", ["malformed_value"]),
        ("quantity", " 7", None, "malformed", ["malformed_value"]),
        ("quantity", "NaN", None, "malformed", ["malformed_value"]),
        ("quantity", "0", "0", "unsupported", ["unsupported_input"]),
        ("unit_price", "0", "0", "unsupported", ["unsupported_input"]),
        (
            "line_amount",
            "-10000000000000000.00",
            None,
            "out_of_range",
            ["out_of_range", "unsupported_negative_amount"],
        ),
        ("quantity", "1000000000000", None, "out_of_range", ["out_of_range"]),
        ("quantity", "999999999999.999", "999999999999.999", "present", []),
        ("line_number", "0", None, "malformed", ["malformed_value"]),
        ("line_number", "2147483648", None, "out_of_range", ["out_of_range"]),
        ("invoice_number", "bad id", None, "malformed", ["malformed_value"]),
        ("invoice_number", "x" * 257, None, "out_of_range", ["out_of_range"]),
        ("supplier_name", "x" * 4097, None, "out_of_range", ["out_of_range"]),
        ("currency", "EUR", "EUR", "unsupported", ["unsupported_currency"]),
        ("unit", "KG", "KG", "unsupported", ["unsupported_input"]),
        ("invoice_date", "2026-02-30", None, "malformed", ["malformed_value"]),
        ("line_amount", "-0.00", "0", "present", []),
    ],
)
def test_fixture_domains(name, raw, value, status, codes):
    assert validate(name, raw) == (value, status, codes)


def correction(req, path, raw):
    return Correction(
        correction_id=uid("correction"),
        organization_id=req.identity.organization_id,
        case_id=req.identity.case_id,
        input_revision="1",
        field_path=path,
        replacement_raw=raw,
        actor_id=uid("actor"),
        authority_reference="synthetic-authorized-record:1",
        recorded_at="2026-11-17T17:00:00-05:00",
    )


def test_valid_and_invalid_corrections():
    req = request(csv_data([{**HEADER, **LINE, "quantity": "40.0001"}]))
    first = ExtractionRunner()(req)
    f = next(f for f in first.fields if f.field_path.endswith(".quantity"))
    assert f.value is None and any(
        "required_field_blocked" in b for b in first.blockers
    )
    for raw, expected in [("40", "40"), ("bad", None)]:
        result = ExtractionRunner()(
            req.model_copy(
                update={"corrections": (correction(req, f.field_path, raw),)}
            )
        )
        effective = next(x for x in result.fields if x.field_path == f.field_path)
        assert effective.value == expected and effective.original == f.original
        assert effective.original_findings == f.original_findings
        assert effective.correction.replacement_raw == raw
        assert bool(effective.findings) == (expected is None)
        assert effective.method == "correction"


@pytest.mark.parametrize(
    "change",
    [
        {"input_revision": "2"},
        {"case_id": uid("other")},
        {"authority_reference": ""},
        {"recorded_at": "2026-11-17"},
    ],
)
def test_correction_scope(change):
    req = request()
    path = f"records.{req.documents[0].records[0].source_record_id}.quantity"
    c = correction(req, path, "4").model_dump()
    c.update(change)
    data = req.model_dump(mode="json")
    data["corrections"] = [c]
    with pytest.raises(ValueError):
        ExtractionRequest.model_validate_json(__import__("json").dumps(data))


def test_repeated_lines_and_unrelated_structure_survive_correction():
    req = request(csv_data([{**HEADER, **LINE}, {**HEADER, **LINE, "tax": "1"}]))
    result = ExtractionRunner()(req)
    assert sum("repeated_line_number" in b for b in result.blockers) == 2
    tax = next(f for f in result.fields if f.field_path.endswith(".tax"))
    result = ExtractionRunner()(
        req.model_copy(update={"corrections": (correction(req, tax.field_path, "0"),)})
    )
    assert any("repeated_line_number" in b for b in result.blockers)
    assert any("record_structure_conflict" in b for b in result.blockers)


def test_capacity_comparison_does_not_round_excess_precision():
    value, status, codes = validate(
        "unit_price", "999999999999.999999999999999999999999999999999"
    )
    assert value is None and status == "excess_precision"
    assert codes == ["excess_precision"]
