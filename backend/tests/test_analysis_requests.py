"""Public mutation schema and route safety; integration uses disposable PostgreSQL."""

import json
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.analysis_models import Command
from src.analysis_policy import DEFINITION, canonical
from src.apis import create_app
from src.config import Settings
from src.correction_models import unique_object


def command():
    return dict(
        business_pack_id="procure_to_pay",
        pack_version="fixture-v0.1",
        rule_set_id=str(uuid4()),
        schema_version="application-analysis-v1",
        evaluator_version="fixture-v0.1-zero-v1",
        definition_fingerprint="a" * 64,
        expected_context_generation="1",
    )


@pytest.mark.parametrize(
    "updates",
    [
        {"expected_context_generation": 1},
        {"expected_context_generation": "0"},
        {"expected_case_version": "-1"},
        {"rule_set_id": "not-a-uuid"},
        {"definition_fingerprint": "x" * 64},
        {"pack_version": "a" * 257},
        {"labels": {}},
        {"business_pack_id": ""},
    ],
)
def test_closed_commands(updates):
    with pytest.raises(ValidationError):
        Command.model_validate_json(json.dumps(dict(command(), **updates)), strict=True)


def test_duplicate_json_members_are_not_silently_discarded():
    with pytest.raises(ValueError):
        json.loads(
            '{"pack_version":"1","pack_version":"2"}', object_pairs_hook=unique_object
        )


def test_policy_is_explicit_exact_and_nonempty():
    assert DEFINITION["amount_tolerance"] == "0"
    assert DEFINITION["missing_values"] == "unknown"
    assert canonical(DEFINITION) == canonical(dict(reversed(list(DEFINITION.items()))))


def test_no_database_capability_does_not_claim_submission():
    app = create_app(Settings(_env_file=None))
    path = f"/api/v1/organizations/{uuid4()}/batches/{uuid4()}/analysis"
    with TestClient(app) as client:
        response = client.post(path, json=command())
        assert response.status_code in (401, 403)
        assert "id" not in response.json()


def test_mutation_contract_publishes_security_and_accepted_receipt():
    schema = create_app(Settings(_env_file=None)).openapi()
    for path in (
        "/api/v1/organizations/{organization_id}/batches/{batch_id}/analysis",
        "/api/v1/organizations/{organization_id}/cases/{case_id}/analysis",
    ):
        op = schema["paths"][path]["post"]
        required = {p["name"] for p in op["parameters"] if p.get("required")}
        assert {"Origin", "X-CSRF-Token", "Idempotency-Key"} <= required
        assert "202" in op["responses"]


@pytest.mark.parametrize("field", ["matching", "model", "OPENAI_API_KEY"])
def test_browser_cannot_select_matching_provider_or_credentials(field):
    with pytest.raises(ValidationError):
        Command.model_validate_json(json.dumps(dict(command(), **{field: "forbidden"})))
