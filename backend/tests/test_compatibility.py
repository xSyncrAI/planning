"""Compatibility failures that would break real strict consumers."""

from copy import deepcopy

import pytest

from src.contracts.compatibility import ReviewRequired, compare, enforce_version


@pytest.fixture
def contract():
    return {
        "info": {"version": "1.0.0"},
        "paths": {
            "/sample": {
                "get": {
                    "responses": {
                        "200": {
                            "content": {
                                "application/json": {
                                    "schema": {"$ref": "#/components/schemas/Result"}
                                }
                            }
                        }
                    }
                }
            }
        },
        "components": {
            "schemas": {
                "Result": {
                    "type": "object",
                    "additionalProperties": False,
                    "properties": {"status": {"type": "string", "enum": ["completed"]}},
                    "required": ["status"],
                }
            }
        },
    }


@pytest.mark.parametrize(
    "kind", ["remove", "type", "status", "header", "field", "enum"]
)
def test_rejects_breaking_changes(contract, kind):
    new = deepcopy(contract)
    operation = new["paths"]["/sample"]["get"]
    result = new["components"]["schemas"]["Result"]
    if kind == "remove":
        new["paths"].clear()
    elif kind == "type":
        result["properties"]["status"]["type"] = "number"
    elif kind == "status":
        operation["responses"]["201"] = operation["responses"].pop("200")
    elif kind == "header":
        operation["responses"]["200"]["headers"] = {
            "X-Required": {"schema": {"type": "string"}}
        }
    elif kind == "field":
        result["properties"]["new_field"] = {"type": "string"}
    else:
        result["properties"]["status"]["enum"].append("failed")
    report = compare(contract, new)
    assert report["breaking"]
    with pytest.raises(ValueError):
        enforce_version("1.0.0", "1.1.0", [report])
    enforce_version("1.0.0", "2.0.0", [report], True)


def test_additive_operation_and_documentation(contract):
    new = deepcopy(contract)
    new["paths"]["/another"] = new["paths"]["/sample"]
    new["info"]["description"] = "clearer description"
    report = compare(contract, new)
    assert not report["breaking"] and report["additive"]
    enforce_version("1.0.0", "1.1.0", [report])
    with pytest.raises(ValueError):
        enforce_version("1.0.0", "1.0.1", [report])


def test_unsupported_reference_does_not_pass(contract):
    contract["components"]["schemas"]["Result"] = {
        "$ref": "https://example.test/schema"
    }
    with pytest.raises(ReviewRequired):
        compare(contract, contract)


def test_named_title_property_is_not_stripped(contract):
    new = deepcopy(contract)
    new["components"]["schemas"]["Result"]["properties"]["title"] = {"type": "string"}
    assert compare(contract, new)["breaking"]
