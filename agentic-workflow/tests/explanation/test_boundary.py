import json

import pytest

from src.contracts.explanation import ExplanationRequest
from tests.explanation.helpers import request
from tests.extraction.helpers import uid


def test_closed_roundtrip():
    req = request()
    assert ExplanationRequest.model_validate_json(req.model_dump_json()) == req
    for key in ("expected", "labels", "seed", "family_id"):
        data = req.model_dump(mode="json")
        data[key] = "secret"
        with pytest.raises(ValueError):
            ExplanationRequest.model_validate_json(json.dumps(data))


@pytest.mark.parametrize(
    "key,value", [("organization_id", uid("foreign")), ("batch_context_version", "2")]
)
def test_context_correlation(key, value):
    data = request().model_dump(mode="json")
    data["reconciliation_result"][key] = value
    with pytest.raises(ValueError):
        ExplanationRequest.model_validate_json(json.dumps(data))


def test_verified_replay_and_tampering():
    from src.workflows.business_budget import ProcessingFailure
    from src.workflows.explanation import ExplanationRunner

    req = request()
    assert ExplanationRunner()(req).reconciliation == req.reconciliation_result
    check = req.reconciliation_result.checks[0]
    for update in (
        {"compared": {"invented": "99"}},
        {"result": "fail"},
        {"references": ("foreign",)},
        {"participants": ()},
    ):
        bad = req.reconciliation_result.model_copy(
            update={
                "checks": (
                    check.model_copy(update=update),
                    *req.reconciliation_result.checks[1:],
                )
            }
        )
        with pytest.raises(ProcessingFailure):
            ExplanationRunner()(req.model_copy(update={"reconciliation_result": bad}))
