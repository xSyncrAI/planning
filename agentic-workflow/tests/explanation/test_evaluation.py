import asyncio
from decimal import Decimal

import pytest

from src.explanation_evaluate import evaluate, score
from src.workflows.explanation import ExplanationRunner
from src.workflows.explanation_provider import ScriptedPresenter
from tests.explanation.helpers import request


def test_independent_scoring_and_planting_errors():
    req = request()
    r = ExplanationRunner()(req)
    check = req.reconciliation_result.checks[0]
    labels = {check.id: {"result": check.result, "compared": check.compared}}
    assert score(r, req.reconciliation_result, labels)["label_errors"] == []
    assert score(r, req.reconciliation_result, {check.id: {"result": "fake"}})[
        "label_errors"
    ] == [check.id]
    bad = r.model_copy(update={"sentences": ("invented with genuine reference",)})
    assert score(bad, req.reconciliation_result)["claim_validity"] == 0
    bad = r.model_copy(update={"citation_index": ()})
    assert score(bad, req.reconciliation_result)["reference_validity"] == 0


def test_bounded_mocked_run_and_no_labels_in_provider():
    req = request()
    providers = []

    def factory():
        p = ScriptedPresenter()
        providers.append(p)
        return p

    report = asyncio.run(
        evaluate(
            [("clean", req)],
            provider_factory=factory,
            labels={"clean": {}},
            ceiling=Decimal("1"),
            input_rate=Decimal("1"),
            output_rate=Decimal("1"),
        )
    )
    assert (
        report["claim_validity"]
        == report["reference_validity"]
        == report["required_coverage"]
        == 1
    )
    assert report["attempts"] == 1 and report["case_count"] == 1
    assert "labels" not in providers[0].calls[0][0]
    assert Decimal(report["reserved_cost_usd"]) <= Decimal("1")


def test_budget_refused_before_dispatch():
    req = request()

    def forbidden():
        raise AssertionError("must not construct provider")

    for kwargs in (
        {"ceiling": Decimal("0")},
        {"ceiling": Decimal("0.000001")},
        {"ceiling": Decimal("NaN")},
    ):
        with pytest.raises(ValueError):
            asyncio.run(
                evaluate(
                    [("clean", req)],
                    provider_factory=forbidden,
                    input_rate=Decimal("1"),
                    output_rate=Decimal("1"),
                    **kwargs,
                )
            )
    with pytest.raises(ValueError):
        asyncio.run(evaluate([("clean", req)] * 11))
