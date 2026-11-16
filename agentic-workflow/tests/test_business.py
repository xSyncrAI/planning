import asyncio
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from src.contracts.business import BusinessRequest, BusinessResult, Claim, Explanation
from src.workflows.business import STEPS, BusinessRunner, validate_result
from src.workflows.business_budget import Budget, ProcessingFailure, TransientError
from src.workflows.business_providers import ScriptedProvider

SERVICE = Path(__file__).resolve().parents[1]


@pytest.fixture
def payload():
    return json.loads((SERVICE / "examples/business-request.json").read_text())


def request(payload):
    return BusinessRequest.model_validate_json(json.dumps(payload))


def cell(payload, name, value):
    source = next(s for s in payload["sources"] if s["location"]["column"] == name)
    old = source["text_raw"]
    doc = payload["documents"][0]
    columns, row = doc["content"].splitlines()
    values = row.split(",")
    values[columns.split(",").index(name)] = value
    doc["content"] = columns + "\r\n" + ",".join(values) + "\r\n"
    doc["content_hash"] = hashlib.sha256(doc["content"].encode()).hexdigest()
    source["text_raw"] = value
    for s in payload["sources"]:
        s["content_hash"] = doc["content_hash"]
    return old


def test_graph_and_isolation(payload):
    runner = BusinessRunner()
    req = request(payload)
    original = req.model_dump_json()
    result = runner(req)
    assert result.execution.steps == STEPS
    assert result.checks[0].compared_values == ("20.00", "20")
    assert result.checks[0].result == "pass"
    assert result.checks[1].method == "stub"
    assert result.links.confirmed is False
    assert result.analysis.clearance_eligible is False
    assert result.metadata.model_version is None
    assert len(result.execution.attempts) == 3
    again = runner(req)
    assert result.execution.attempt_id != again.execution.attempt_id
    assert result.checks == again.checks
    assert req.model_dump_json() == original
    payload["metadata"]["request_id"] = str(uuid4())
    cell(payload, "quantity", "3")
    changed = runner(request(payload))
    assert changed.checks[0].compared_values == ("30.00", "20")
    assert changed.checks[0].result == "fail"


def test_review_branch_and_invalid_scale(payload):
    cell(payload, "invoice_date", "")
    payload["context"]["po_line_id"] = None
    result = BusinessRunner()(request(payload))
    assert result.checks[0].result == "pass"
    assert result.checks[1].result == "unable_to_evaluate"
    assert "missing_po_link" in result.analysis.review_blockers
    assert "invalid_or_missing:invoice_date" in result.analysis.review_blockers
    cell(payload, "quantity", "2.1234")
    result = BusinessRunner()(request(payload))
    quantity = next(f for f in result.fields if f.name == "quantity")
    assert (quantity.raw, quantity.value, quantity.finding) == (
        "2.1234",
        None,
        "invalid",
    )
    assert result.checks[0].result == "unable_to_evaluate"


@pytest.mark.parametrize(
    "tamper",
    [
        lambda r: r.model_copy(
            update={"metadata": r.metadata.model_copy(update={"input_revision": "2"})}
        ),
        lambda r: r.model_copy(update={"sources": r.sources[:-1]}),
        lambda r: r.model_copy(
            update={
                "lineage": (
                    r.lineage[0].model_copy(
                        update={"inputs": (r.lineage[0].reference_id,)}
                    ),
                )
            }
        ),
        lambda r: r.model_copy(
            update={
                "lineage": (
                    r.lineage[0].model_copy(update={"inputs": (str(uuid4()),)}),
                )
            }
        ),
        lambda r: r.model_copy(
            update={
                "explanation": Explanation(
                    claims=(Claim(check_id=str(uuid4()), result="pass"),), method="stub"
                )
            }
        ),
    ],
)
def test_final_tampering(payload, tamper):
    req = request(payload)
    with pytest.raises(ValueError):
        validate_result(tamper(BusinessRunner()(req)), req)


def test_bad_extraction_permanent(payload):
    provider = ScriptedProvider(extract=[{"bogus": "private evidence"}])
    with pytest.raises(ProcessingFailure) as caught:
        BusinessRunner(provider)(request(payload))
    assert caught.value.code == "invalid_response"
    assert len(caught.value.attempts) == 1


def test_unconfirmed_and_fallback(payload):
    provider = ScriptedProvider(
        match=[{"supplier_id": None, "po_line_id": None, "confirmed": True}],
        explain=[{"invented": "claim"}],
    )
    result = BusinessRunner(provider)(request(payload))
    assert result.links.po_line_id is None
    assert result.checks[0].result == "pass"
    assert result.explanation.method == "deterministic_fallback"
    assert any(w.startswith("matching_unavailable") for w in result.warnings)
    assert any(w.startswith("explanation_fallback") for w in result.warnings)


class Clock:
    def __init__(self):
        self.now = 0.0
        self.waits = []

    def __call__(self):
        return self.now

    async def sleep(self, delay):
        self.waits.append(delay)
        self.now += delay


def budget(clock):
    return Budget(clock=clock, sleep=clock.sleep, jitter=lambda: 0.25)


def test_retry_six_attempts_and_no_seventh(payload):
    clock = Clock()
    control = budget(clock)
    provider = ScriptedProvider(
        extract=[TransientError("connection")],
        match=[TransientError("rate_limit", 2)],
        explain=[TransientError("server")],
    )
    result = BusinessRunner(provider, lambda: control)(request(payload))
    assert len(result.execution.attempts) == 6
    assert clock.waits == [1.25, 2, 1.25]
    dispatched = []

    async def operation(timeout):
        dispatched.append(timeout)

    # Check total guard independently even if an operation was newly eligible.
    control.operations.clear()
    with pytest.raises(ProcessingFailure, match="provider_budget_exhausted"):
        asyncio.run(control.call("extract", operation, lambda x: x))
    assert dispatched == []


def test_per_operation_and_exhausted_stages(payload):
    clock = Clock()
    provider = ScriptedProvider(
        match=[TransientError("timeout"), TransientError("server")],
        explain=[TransientError("server"), TransientError("server")],
    )
    result = BusinessRunner(provider, lambda: budget(clock))(request(payload))
    assert result.links.po_line_id is None
    assert result.explanation.method == "deterministic_fallback"
    provider = ScriptedProvider(
        extract=[TransientError("server"), TransientError("server")]
    )
    with pytest.raises(ProcessingFailure) as exc:
        BusinessRunner(provider, lambda: budget(clock))(request(payload))
    assert exc.value.retryable and len(exc.value.attempts) == 2


def test_nonfitting_wait_and_operation_reuse():
    clock = Clock()
    control = budget(clock)

    async def failing(timeout):
        raise TransientError("rate_limit", 200)

    with pytest.raises(ProcessingFailure, match="retry_wait_exceeds_deadline"):
        asyncio.run(control.call("extract", failing, lambda x: x))
    assert clock.waits == []
    with pytest.raises(ProcessingFailure, match="operation_already_used"):
        asyncio.run(control.call("extract", failing, lambda x: x))


def test_deadline_and_remaining_timeout(payload):
    clock = Clock()
    control = budget(clock)
    clock.now = 175
    seen = []

    async def slow(data, timeout):
        seen.append(timeout)
        clock.now = 180
        return {}

    with pytest.raises(ProcessingFailure, match="deadline_exhausted"):
        BusinessRunner(ScriptedProvider(extract=[slow]), lambda: control)(
            request(payload)
        )
    assert seen == [5.0]


def test_deadline_after_final_validation(payload):
    clock = Clock()

    class Overrun(BusinessRunner):
        async def validate_result(self, state):
            result = await super().validate_result(state)
            clock.now = 180
            return result

    with pytest.raises(ProcessingFailure, match="deadline_exhausted"):
        Overrun(budget_factory=lambda: budget(clock))(request(payload))


def test_cancellable_timeout():
    cancelled = []

    async def run():
        control = Budget()
        control.deadline = control.clock() + 0.02

        async def blocking(timeout):
            try:
                await asyncio.sleep(60)
            finally:
                cancelled.append(True)

        with pytest.raises(ProcessingFailure):
            await control.call("extract", blocking, lambda x: x)

    asyncio.run(run())
    assert cancelled == [True]


def cli(data):
    environment = {
        k: v
        for k, v in os.environ.items()
        if not any(s in k for s in ("API_KEY", "LANGSMITH", "DATABASE"))
    }
    return subprocess.run(
        [sys.executable, "-m", "src.business_worker"],
        input=data,
        capture_output=True,
        cwd=SERVICE,
        env=environment,
    )


def test_cli(payload):
    result = cli(json.dumps(payload).encode())
    assert result.returncode == 0 and not result.stderr
    assert BusinessResult.model_validate_json(result.stdout).demonstration is True
    for data in (b"{", b"x" * (1024 * 1024 + 1)):
        failed = cli(data)
        assert failed.returncode == 2 and not failed.stdout
        assert b"Traceback" not in failed.stderr
    payload["sources"][0]["text_raw"] = "private evidence"
    failed = cli(json.dumps(payload).encode())
    assert failed.returncode == 1 and not failed.stdout
    assert (
        b"private evidence" not in failed.stderr and b"Traceback" not in failed.stderr
    )


@pytest.mark.parametrize(
    "name,value,expected",
    [
        ("quantity", "2.5", "25.00"),
        ("unit_price", "0.0025", "0.01"),
    ],
)
def test_round_half_up(payload, name, value, expected):
    cell(payload, name, value)
    assert BusinessRunner()(request(payload)).lineage[0].value == expected


@pytest.mark.parametrize(
    "name,value",
    [
        ("quantity", "0"),
        ("unit_price", "-10"),
        ("line_amount", "-20"),
    ],
)
def test_unsupported_domain_preserves_value(payload, name, value):
    cell(payload, name, value)
    result = BusinessRunner()(request(payload))
    field = next(f for f in result.fields if f.name == name)
    assert field.value == value and field.finding == "unsupported"
    assert result.checks[0].issue_category == "unsupported"
    assert result.checks[0].result == "unable_to_evaluate"


def test_computation_and_policy_tampering(payload):
    req = request(payload)
    result = BusinessRunner()(req)
    variants = [
        result.model_copy(
            update={"lineage": (result.lineage[0].model_copy(update={"value": "999"}),)}
        ),
        result.model_copy(
            update={
                "checks": (
                    result.checks[0].model_copy(update={"result": "fail"}),
                    result.checks[1],
                )
            }
        ),
        result.model_copy(
            update={
                "analysis": result.analysis.model_copy(update={"review_blockers": ()})
            }
        ),
        result.model_copy(
            update={
                "links": result.links.model_copy(update={"po_line_id": str(uuid4())})
            }
        ),
    ]
    for invalid in variants:
        with pytest.raises(ValueError):
            validate_result(invalid, req)


def test_final_failure_emits_no_completed_result(payload):
    class InvalidFinal(BusinessRunner):
        async def validate_result(self, state):
            output = await super().validate_result(state)
            output["result"] = output["result"].model_copy(
                update={
                    "metadata": output["result"].metadata.model_copy(
                        update={"input_revision": "999"}
                    )
                }
            )
            return output

    with pytest.raises(ProcessingFailure):
        InvalidFinal()(request(payload))


def test_stage_failure_metadata(payload):
    payload["sources"][0]["text_raw"] = "tampered"
    with pytest.raises(ProcessingFailure) as exc:
        BusinessRunner()(request(payload))
    assert exc.value.stage == "resolve_evidence"
    assert exc.value.attempts == ()


def test_extraction_reference_validation(payload):
    async def invented(sources, timeout):
        return {
            "fields": (
                {
                    "name": "quantity",
                    "raw": "999",
                    "reference_id": sources[0].reference_id,
                },
            )
        }

    with pytest.raises(ProcessingFailure, match="invalid_response"):
        BusinessRunner(ScriptedProvider(extract=[invented]))(request(payload))


def test_explanation_invented_citation_falls_back(payload):
    async def invented(data, timeout):
        return Explanation(
            claims=(Claim(check_id=str(uuid4()), result="pass"),), method="stub"
        )

    result = BusinessRunner(ScriptedProvider(explain=[invented]))(request(payload))
    assert result.explanation.method == "deterministic_fallback"
    assert result.checks[0].result == "pass"


def test_provider_permanent_exception_does_not_retry(payload):
    with pytest.raises(ProcessingFailure) as exc:
        BusinessRunner(ScriptedProvider(extract=[RuntimeError("secret")]))(
            request(payload)
        )
    assert len(exc.value.attempts) == 1 and not exc.value.retryable


def test_evidence_deadline_cancellation(payload):
    cancelled = []

    class SlowEvidence(BusinessRunner):
        async def resolve_evidence(self, state):
            async def operation():
                try:
                    await asyncio.sleep(60)
                finally:
                    cancelled.append(True)

            await state["budget"].local("resolve_evidence", operation)

    def short_budget():
        control = Budget()
        control.deadline = control.clock() + 0.02
        return control

    with pytest.raises(ProcessingFailure, match="deadline_exhausted"):
        SlowEvidence(budget_factory=short_budget)(request(payload))
    assert cancelled == [True]
