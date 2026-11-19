import re
from pathlib import Path

from src.apis import create_app
from src.config import Settings
from src.contracts.check import check_correction_examples


def test_executable_correction_examples():
    check_correction_examples(Path(__file__).resolve().parents[1] / "contracts")


def test_correction_openapi_bounds_and_path_parameters():
    schema = create_app(Settings(_env_file=None)).openapi()
    base = "/api/v1/organizations/{organization_id}/cases/{case_id}"
    paths = {
        p: v
        for p, v in schema["paths"].items()
        if p.startswith(base) and ("/corrections" in p or "/revisions" in p)
    }
    assert len(paths) == 7
    for path, methods in paths.items():
        for operation in methods.values():
            declared = {p["name"] for p in operation["parameters"] if p["in"] == "path"}
            assert declared == set(re.findall(r"\{([^}]+)\}", path))
            assert operation["security"] == [{"OwnerCookie": []}]
    body = paths[base + "/corrections"]["post"]["requestBody"]["content"][
        "application/json"
    ]["schema"]
    assert body["additionalProperties"] is False
    assert body["properties"]["fields"]["maxItems"] == 100
    assert (
        body["properties"]["fields"]["items"]["properties"]["citation_ids"]["maxItems"]
        == 32
    )
    assert "$ref" not in str(body)
    params = paths[base + "/corrections"]["post"]["parameters"]
    assert {p["name"] for p in params if p["in"] == "header" and p.get("required")} == {
        "Origin",
        "X-CSRF-Token",
    }
    assert not any(
        p["in"] == "query"
        for p in paths[base + "/corrections/{command_id}"]["get"]["parameters"]
    )
