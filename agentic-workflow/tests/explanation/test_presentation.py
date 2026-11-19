import asyncio

import pytest

from src.contracts.explanation import ExplanationAttempt, Selection
from src.workflows.business_budget import Budget, ProcessingFailure, TransientError
from src.workflows.explanation import ExplanationRunner
from src.workflows.explanation_provider import ScriptedPresenter
from tests.explanation.helpers import request
from tests.extraction.helpers import uid
from tests.reconciliation.helpers import batch, invoice


def budget():
    async def wait(_):
        pass

    return Budget(sleep=wait, jitter=lambda: 0, attempt_factory=ExplanationAttempt)


@pytest.mark.parametrize(
    "response",
    [
        {"finding_ids": [uid("foreign")]},
        {"finding_ids": [], "prose": "approve"},
        {"finding_ids": []},
    ],
)
def test_invalid_fallback(response):
    req = request(batch([invoice(quantity="")]))
    p = ScriptedPresenter(response)
    r = asyncio.run(ExplanationRunner(p).run(req, budget=budget()))
    expected = ExplanationRunner()(req)
    assert r.method == "deterministic_fallback" and r.warnings
    assert r.findings == expected.findings and r.sentences == expected.sentences
    assert len(p.calls) == 1 and len(r.attempts) == 1


def test_duplicates_and_omitted_uncertainty():
    req = request(batch([invoice(quantity="")]))
    ids = tuple(c.id for c in req.reconciliation_result.checks)
    for selected in (
        ids + ids[:1],
        tuple(c.id for c in req.reconciliation_result.checks if c.result == "pass"),
    ):
        p = ScriptedPresenter(Selection(finding_ids=selected))
        r = ExplanationRunner(p)(req)
        assert r.method == "deterministic_fallback"


def test_valid_selection_and_immutable_facts():
    req = request()
    r = ExplanationRunner(ScriptedPresenter())(req)
    assert r.method == "model_selected" and len(r.attempts) == 1
    assert r.reconciliation == req.reconciliation_result
    assert not r.provider_records and r.model_version is None


@pytest.mark.parametrize(
    "error",
    [
        TransientError("timeout"),
        TransientError("connection"),
        TransientError("rate_limit"),
        TransientError("server"),
    ],
)
def test_single_transient_retry(error):
    p = ScriptedPresenter(error)
    r = asyncio.run(ExplanationRunner(p).run(request(), budget=budget()))
    assert r.method == "model_selected" and len(p.calls) == 2
    assert [a.number for a in r.attempts] == [1, 2]
    p = ScriptedPresenter(error, error)
    r = asyncio.run(ExplanationRunner(p).run(request(), budget=budget()))
    assert r.method == "deterministic_fallback" and len(p.calls) == 2


def test_exhausted_cap_and_nonfitting_retry():
    b = budget()
    b.attempts = [
        ExplanationAttempt(
            stage="explain", number=1, timeout_seconds=1.0, outcome="done"
        )
    ] * 6
    p = ScriptedPresenter()
    r = asyncio.run(ExplanationRunner(p).run(request(), budget=b))
    assert not p.calls and r.warnings == (
        "explanation_fallback:provider_budget_exhausted",
    )
    p = ScriptedPresenter(TransientError("rate_limit", retry_after=200))
    r = asyncio.run(ExplanationRunner(p).run(request(), budget=budget()))
    assert len(p.calls) == 1 and r.method == "deterministic_fallback"


def test_deadline_no_completion():
    clock = [0.0]
    b = Budget(clock=lambda: clock[0], attempt_factory=ExplanationAttempt)

    async def expire(data, timeout):
        clock[0] = 181.0
        return Selection(finding_ids=tuple(f["check"]["id"] for f in data["findings"]))

    with pytest.raises(ProcessingFailure, match="deadline_exhausted"):
        asyncio.run(
            ExplanationRunner(ScriptedPresenter(expire)).run(request(), budget=b)
        )


def test_payload_limit_and_response_limit(monkeypatch):
    import src.workflows.explanation as module

    p = ScriptedPresenter()
    monkeypatch.setattr(module, "MAX_PROVIDER_BYTES", 1)
    r = ExplanationRunner(p)(request())
    assert not p.calls and r.method == "deterministic_fallback"
    assert "presentation_limit" in r.warnings[0]
    monkeypatch.setattr(module, "MAX_PROVIDER_BYTES", 1000000)
    monkeypatch.setattr(module, "MAX_RESPONSE_BYTES", 1)
    r = ExplanationRunner(ScriptedPresenter())(request())
    assert r.method == "deterministic_fallback" and len(r.attempts) == 1
