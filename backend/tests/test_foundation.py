"""Exact wire values and cross-field contract assertions; no business writes."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.contracts.foundation import canonical_decimal, validate_component

EXAMPLES = json.loads(
    (Path(__file__).parents[1] / "contracts/examples/components.json").read_text()
)


@pytest.mark.parametrize("example", EXAMPLES, ids=lambda e: e["name"])
def test_component_example(example):
    if example["valid"]:
        validate_component(example["component"], example["value"])
    else:
        with pytest.raises(ValidationError):
            validate_component(example["component"], example["value"])


def test_canonical_output_without_arithmetic_rounding():
    example = EXAMPLES[0]
    value = validate_component(example["component"], example["value"]).model_dump()
    assert value["quantity"] == "40"
    assert value["stated_amount"] is None
    assert value["revision"] == "9007199254740993"
    assert value["derived_decimal"] == example["value"]["derived_decimal"]
    assert canonical_decimal("-0.000") == "0"
