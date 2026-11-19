import asyncio

import pytest

from src.contracts.explanation import ExplanationAttempt
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.explanation import STEPS, ExplanationRunner
from src.workflows.explanation_provider import ScriptedPresenter
from tests.explanation.helpers import request


@pytest.mark.parametrize("stage", STEPS)
def test_deadline_at_each_stage(stage):
    req = request()
    clock = [0.0]
    b = Budget(clock=lambda: clock[0], attempt_factory=ExplanationAttempt)
    r = ExplanationRunner()
    original = getattr(r, stage)

    async def wrapped(state):
        clock[0] = 181.0
        return await original(state)

    # Graph captures methods at construction, so subclass before compiling.
    class Expiring(ExplanationRunner):
        pass

    async def method(self, state):
        return await wrapped(state)

    setattr(Expiring, stage, method)
    with pytest.raises(ProcessingFailure, match="deadline_exhausted"):
        asyncio.run(Expiring().run(req, budget=b))


def test_input_output_limits(monkeypatch):
    import src.workflows.explanation as mod

    req = request()
    size = len(req.model_dump_json().encode())
    monkeypatch.setattr(mod, "MAX_BYTES", size - 1)
    with pytest.raises(ProcessingFailure):
        ExplanationRunner()(req)
    monkeypatch.setattr(mod, "MAX_BYTES", size)
    # Input fits exactly, but this fixture's completed result is larger.
    with pytest.raises(ProcessingFailure) as exc:
        ExplanationRunner()(req)
    assert str(exc.value.__cause__) == "explanation_output_limit"
    monkeypatch.setattr(mod, "MAX_BYTES", 64 * 1024 * 1024)
    result = ExplanationRunner()(req)
    monkeypatch.setattr(mod, "MAX_BYTES", len(result.model_dump_json().encode()))
    assert ExplanationRunner()(req) == result


def test_cancelled_provider_leaves_no_work():
    req = request()
    active = []

    async def slow(data, timeout):
        active.append(True)
        try:
            await asyncio.Event().wait()
        finally:
            active.pop()

    class FastBudget(Budget):
        def remaining(self, stage):
            super().remaining(stage)
            return 0.03 if stage == "explain" else 10.0

    b = FastBudget(attempt_factory=ExplanationAttempt)
    # Retry cannot fit remaining time; cancelled coroutine is awaited/cleaned.
    result = asyncio.run(ExplanationRunner(ScriptedPresenter(slow)).run(req, budget=b))
    assert result.method == "deterministic_fallback" and not active
