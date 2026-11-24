"""Independent application acceptance of synthetic real-pipeline PDF results."""

import copy
import json
from pathlib import Path

import pytest

from src.business_policy import validate
from src.contracts.business_v4 import BusinessSubmissionV4
from src.pdf_acceptance import interpreted

ROOT = Path(__file__).parent / "integration"


def fixture():
    return BusinessSubmissionV4.model_validate_json(
        (ROOT / "pdf-envelope.json").read_text()
    ), json.loads((ROOT / "pdf-result.json").read_text())


def test_independent_application_accepts_mixed_pdf_shared_failures():
    envelope, result = fixture()
    accepted = validate(result, envelope)
    assert len(accepted.extractions) == 1
    assert all(c.result == "fail" for c in accepted.checks if c.scope == "po_line")


@pytest.mark.parametrize(
    "change",
    ["raw", "region", "profile", "omitted", "blocker", "line_amount", "total", "model"],
)
def test_independent_application_rejects_tampered_values_and_facts(change):
    env, result = fixture()
    value = copy.deepcopy(result)
    if change == "raw":
        next(f for f in value["extractions"][0]["fields"] if f["raw"])["raw"] = (
            "forged but genuine span"
        )
    elif change == "region":
        next(f for f in value["extractions"][0]["fields"] if f["spans"])["spans"][0][
            "region"
        ] = "r9999"
    elif change == "profile":
        value["extractions"][0]["configuration_fingerprint"] = "0" * 64
    elif change == "omitted":
        value["extractions"] = []
    elif change == "blocker":
        case = next(
            m["case_id"]
            for m in env.context.registry
            if m["source_record_id"] == env.documents[-1].source_records[0]["id"]
        )
        value["blockers"][case] = []
    elif change == "model":
        value["extractions"][0]["calls"][0]["returned_model"] = "forged-model"
    else:
        typ = (
            "line_arithmetic" if change == "line_amount" else "invoice_total_arithmetic"
        )
        check = next(
            c
            for c in value["checks"]
            if c["check_type"] == typ
            and ":lines." in c["subject"]
            or c["check_type"] == typ
            and change == "total"
            and c["subject"] == str(env.context.registry[-1]["case_id"])
        )
        check["compared"]["forged"] = "999"
    with pytest.raises(ValueError):
        validate(value, env)


@pytest.mark.parametrize(
    "name,raw,formatted,value,status",
    [
        ("invoice_total", "$1,234.00", True, "1234", "present"),
        ("quantity", "2.0000", True, "2", "present"),
        ("quantity", "2.0001", True, None, "excess_precision"),
        ("unit_price", "0", True, "0", "unsupported"),
        ("tax", None, True, None, "missing"),
        ("invoice_total", "$1,234.00", False, None, "malformed"),
    ],
)
def test_independent_exact_decimal_and_correction_syntax(
    name, raw, formatted, value, status
):
    field = interpreted(name, raw, formatted=formatted)
    assert (field["value"], field["status"]) == (value, status)
