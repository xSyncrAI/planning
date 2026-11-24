"""Untrusted SDK metadata and failure-accounting regressions; no live calls."""

import asyncio
from types import SimpleNamespace

import httpx
import pytest
from openai import AsyncOpenAI

from src.workflows import extraction_provider as module
from src.workflows.business_budget import ProcessingFailure
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_pdf import parse_pdf
from tests.extraction.helpers import request
from tests.extraction.test_pdf import EXAMPLES, local_parser
from tests.extraction.test_provider import (
    no_delay_budget,
    settings,
    transport_response,
)


def run(data=None, *, status=200, monkeypatch=None, constructor=None):
    """Run the compiled graph through the real SDK and capture failure records."""
    calls = []
    records = []

    def handler(req):
        calls.append(req)
        return httpx.Response(status, json=data)

    async def invoke():
        client = AsyncOpenAI(
            api_key="unit-test-secret",
            max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        )
        extractor = module.OpenAIExtractor(settings(), client=client)
        if constructor is not None:
            monkeypatch.setattr(module, "ProviderRecord", constructor)
        try:
            return await ExtractionRunner(
                extractor, parser=local_parser, budget_factory=no_delay_budget
            ).run(request((EXAMPLES / "classic.pdf").read_bytes(), "pdf"))
        finally:
            records.extend(extractor.records)
            records.append(extractor.records.unrecorded)
            await client.close()

    try:
        result, error = asyncio.run(invoke()), None
    except ProcessingFailure as exc:
        result, error = None, exc
    return result, error, calls, records[:-1], records[-1]


def response():
    return transport_response(parse_pdf((EXAMPLES / "classic.pdf").read_bytes()))


@pytest.mark.parametrize("value", [-1, True, False, "500", 1.5, None])
@pytest.mark.parametrize("field", ["input_tokens", "output_tokens"])
def test_usage_types_fail_without_losing_attempts(field, value):
    data = response()
    data["usage"][field] = value
    result, error, calls, records, lost = run(data)
    assert result is None and error is not None
    assert len(calls) == len(error.attempts) == len(records) == 1 and lost == 0
    assert records[0].status == "invalid_usage"
    assert records[0].input_tokens is records[0].output_tokens is None


@pytest.mark.parametrize("usage", [None, {}, {"input_tokens": 1}])
def test_missing_usage_stays_unknown(usage):
    data = response()
    data["usage"] = usage
    result, error, calls, records, lost = run(data)
    assert result is None and error is not None and len(calls) == 1
    assert records[0].status == "invalid_usage" and lost == 0


@pytest.mark.parametrize("field", ["model", "status"])
@pytest.mark.parametrize("value", ["secret\nCANARY", "x" * 10000, None, 42, {}])
def test_untrusted_model_and_status_are_never_recorded(field, value):
    data = response()
    data[field] = value
    result, error, calls, records, lost = run(data)
    assert result is None and error is not None and len(calls) == 1 and lost == 0
    assert records[0].status in {"unexpected_returned_model", "unsupported_status"}
    assert records[0].returned_model in {None, "gpt-6-luna"}
    assert "CANARY" not in records[0].model_dump_json() + str(error)


def test_zero_usage_is_valid_and_boolean_is_not():
    assert module.usage_tokens(SimpleNamespace(input_tokens=0, output_tokens=0)) == (
        0,
        0,
    )
    assert (
        module.usage_tokens(SimpleNamespace(input_tokens=True, output_tokens=0)) is None
    )
    data = response()
    data["usage"].update(input_tokens=0, output_tokens=0, total_tokens=0)
    result, error, calls, _, _ = run(data)
    assert result is not None and error is None and len(calls) == 1


@pytest.mark.parametrize("status,count", [(503, 2), (400, 1)])
def test_record_failure_preserves_original_retry_classification(
    monkeypatch, status, count
):
    def broken(**kwargs):
        raise ValueError("record-canary")

    _, error, calls, records, lost = run(
        {"error": {"message": "provider-canary", "code": "server_error"}},
        status=status,
        monkeypatch=monkeypatch,
        constructor=broken,
    )
    assert error is not None and len(calls) == len(error.attempts) == lost == count
    assert not records
    assert error.attempts[0].outcome == (
        "server" if status == 503 else "invalid_response"
    )
    assert "canary" not in str(error)


def test_success_requires_a_replayable_record(monkeypatch):
    def broken(**kwargs):
        raise ValueError("record-canary")

    result, error, calls, records, lost = run(
        response(), monkeypatch=monkeypatch, constructor=broken
    )
    assert result is None and error is not None and len(calls) == lost == 1
    assert not records and str(error.__cause__) == "provider_record_unavailable"


def test_degraded_record_keeps_replay_identity(monkeypatch):
    original = module.ProviderRecord

    def degraded(**values):
        if values["input_tokens"] is not None:
            raise ValueError("usage-record-canary")
        return original(**values)

    result, error, calls, records, lost = run(
        response(), monkeypatch=monkeypatch, constructor=degraded
    )
    assert result is not None and error is None and len(calls) == 1 and lost == 0
    assert records[0].status == "completed" and records[0].input_tokens is None
    assert records[0].returned_model == "gpt-6-luna"


def test_clearing_records_resets_unknown_accounting():
    records = module.AttemptRecords()
    records.unrecorded = 2
    records.clear()
    assert records.unrecorded == 0 and not records
