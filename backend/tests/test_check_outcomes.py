"""Additive outcome contracts and conservative read behavior."""

import json
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.apis import create_app
from src.case_models import CheckOutcome, CheckOutcomesPage
from src.config import Settings


def test_examples_validate_all_execution_states_and_unavailable_coverage():
    examples = json.loads(
        (
            Path(__file__).parents[1] / "contracts/examples/check-outcomes.json"
        ).read_text()
    )
    pages = [CheckOutcomesPage.model_validate(x["value"]) for x in examples]
    assert {x.execution_state for p in pages for x in p.items} == {
        "completed",
        "pending",
        "not_run",
        "processing_failed",
    }
    assert {x.display_state for p in pages for x in p.items} == {
        "passed",
        "review_needed",
        "not_evaluated",
        "human_resolved",
        "not_applicable",
    }
    assert any(not p.coverage_available and p.totals.applicable is None for p in pages)
    for p in pages:
        if p.coverage_available:
            assert int(p.totals.applicable) == sum(
                int(getattr(p.totals, k))
                for k in ["passed", "review_needed", "not_evaluated", "human_resolved"]
            )


def test_new_route_reauthorizes_and_fails_without_dependencies():
    with TestClient(
        create_app(Settings(_env_file=None, account_local_http=True))
    ) as client:
        base = f"/api/v1/organizations/{uuid4()}/cases/{uuid4()}/check-outcomes"
        assert client.get(base).status_code == 401
        client.cookies.set("xs_owner_local", "a" * 43)
        r = client.get(base)
        assert r.status_code == 503 and r.headers["cache-control"] == "no-store"


def test_models_reject_unknown_states_and_oversized_prose():
    example = json.loads(
        (
            Path(__file__).parents[1] / "contracts/examples/check-outcomes.json"
        ).read_text()
    )[0]["value"]["items"][0]
    for extra in [
        {"execution_state": "success"},
        {"result": "approved"},
        {"sentence": "x" * 4097},
    ]:
        with pytest.raises(ValidationError):
            CheckOutcome.model_validate(example | extra)
