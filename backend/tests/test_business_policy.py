"""Independent outcome gates reject incomplete all-pass and ungrounded output."""

import copy
import json
from pathlib import Path

import pytest

from src.business_policy import outcome, validate
from src.contracts.business_v2 import BusinessResultV2, BusinessSubmissionV2

ROOT = Path(__file__).parent / "integration"


def inputs(clean=True):
    prefix = "clean" if clean else "application"
    request = BusinessSubmissionV2.model_validate_json(
        (ROOT / (prefix + "-envelope.json")).read_text()
    )
    result = json.loads((ROOT / (prefix + "-result.json")).read_text())
    return request, result


def test_real_business_examples_have_distinct_outcomes():
    for clean, expected in [(True, "auto_cleared"), (False, "awaiting_review")]:
        request, result = inputs(clean)
        assert outcome(result, request) == expected
        assert result["production_eligible"] is False


@pytest.mark.parametrize(
    "kind",
    [
        "invoice_total_arithmetic",
        "receipt_coverage",
        "duplicate_detection",
        "required_fields",
        "unit_price_vs_po",
    ],
)
def test_self_consistent_partial_pass_result_still_fails_coverage(kind):
    request, result = inputs()
    removed = next(c["id"] for c in result["checks"] if c["check_type"] == kind)
    result["checks"] = [c for c in result["checks"] if c["id"] != removed]
    result["explanations"] = [
        f for f in result["explanations"] if f["check_id"] != removed
    ]
    result["selected_ids"].remove(removed)
    for ids in result["case_findings"].values():
        if removed in ids:
            ids.remove(removed)
    BusinessResultV2.model_validate_json(json.dumps(result))
    with pytest.raises(
        ValueError,
        match="missing_required_business_checks|missing_shared_quantity_participation",
    ):
        validate(result, request)


@pytest.mark.parametrize(
    "kind", ["sentence", "comparison", "citation", "foreign_case", "provider"]
)
def test_corrupt_business_result_cannot_become_an_outcome(kind):
    request, result = inputs()
    data = copy.deepcopy(result)
    if kind == "sentence":
        data["explanations"][0]["sentence"] = "Approved for payment."
    elif kind == "comparison":
        check = next(c for c in data["checks"] if c["compared"])
        check["compared"][next(iter(check["compared"]))] = "999999"
    elif kind == "citation":
        next(p for p in data["provenance"] if p["kind"] == "source")["citation"][
            "text_raw"
        ] = "invented"
    elif kind == "foreign_case":
        data["case_id"] = "00000000-0000-0000-0000-000000000000"
    else:
        data["model_version"] = "invented-provider"
    with pytest.raises(ValueError):
        outcome(data, request)
