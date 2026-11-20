"""047 replay: extraction attribution must agree across field methods, attempts and
provider records (xSyncrAI-070 review finding 2 and re-review case 3), while
legitimate Anthropic and OpenAI histories still replay. Offline; mock transports
only."""

import asyncio
import contextlib
import json

import httpx
import httpx2
import pytest
from openai import AsyncOpenAI

from src.contracts.extraction import Correction
from src.contracts.matching import MatchingRequest
from src.workflows import business_budget
from src.workflows.business_budget import ProcessingFailure
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_provider import OpenAIExtractor
from src.workflows.extraction_scripted import ScriptedExtractor
from src.workflows.matching import MatchingRunner
from tests.extraction.helpers import uid
from tests.extraction.test_anthropic_provider import (
    anthropic_run,
    example,
    matching_request,
    no_delay_budget,
    ok,
    parsed_for,
)
from tests.extraction.test_pdf import local_parser
from tests.extraction.test_provider import settings as openai_settings
from tests.extraction.test_provider import transport_response
from tests.matching.helpers import make_request


def corrected(req):
    correction = Correction(
        correction_id=uid("correction-pdf"),
        organization_id=req.identity.organization_id,
        case_id=req.identity.case_id,
        input_revision=req.identity.input_revision,
        field_path="header.po_number",
        replacement_raw="PO-9",
        actor_id=uid("actor"),
        authority_reference="local-correction",
        recorded_at="2026-11-19T10:00:00Z",
    )
    return req.model_copy(update={"corrections": (correction,)})


def anthropic_request(with_correction=False, handler=None):
    req = example("classic")
    req = corrected(req) if with_correction else req
    result = anthropic_run(req, handler or ok(parsed_for("classic")))[0]
    return matching_request(req, result)


def replay(request):
    return MatchingRunner(parser=local_parser)(request)


def retry_then_ok():
    calls = []
    good = ok(parsed_for("classic"))

    def handler(req):
        calls.append(req)
        if len(calls) == 1:
            return httpx2.Response(
                529, json=dict(type="error", error=dict(type="overloaded_error"))
            )
        return good(req)

    return handler


TAMPERS = {
    "attempt provider openai": lambda r: r["attempts"][0].update(provider="openai"),
    "attempt provider scripted": lambda r: r["attempts"][0].update(provider="scripted"),
    "attempt model version": lambda r: r["attempts"][0].update(
        model_version="claude-opus-5"
    ),
    "attempt requested model": lambda r: r["attempts"][0].update(
        requested_model="claude-opus-5"
    ),
    "attempt prompt version": lambda r: r["attempts"][0].update(prompt_version="x"),
    "attempt outcome": lambda r: r["attempts"][0].update(outcome="invalid_response"),
    "provider records removed": lambda r: r.update(provider_records=[]),
    "record returned model": lambda r: r["provider_records"][0].update(
        returned_model="claude-opus-5"
    ),
    "record prompt version": lambda r: r["provider_records"][0].update(
        prompt_version="x"
    ),
    "attempts removed": lambda r: r.update(attempts=[]),
}


@pytest.mark.parametrize("with_correction", [False, True])
def test_legitimate_anthropic_results_replay(with_correction):
    request = anthropic_request(with_correction)
    methods = {f.method for f in request.extraction_result.fields}
    assert ("correction" in methods) is with_correction
    assert not replay(request).attempts


def test_supported_retry_history_replays():
    request = anthropic_request(handler=retry_then_ok())
    attempts = request.extraction_result.attempts
    assert [(a.provider, a.outcome) for a in attempts] == [
        ("anthropic", "server"),
        ("anthropic", "completed"),
    ]
    replay(request)


@pytest.mark.parametrize("with_correction", [False, True])
@pytest.mark.parametrize("tamper", sorted(TAMPERS))
def test_tampered_attempt_attribution_is_rejected(tamper, with_correction):
    raw = json.loads(anthropic_request(with_correction).model_dump_json())
    TAMPERS[tamper](raw["extraction_result"])
    with pytest.raises(ProcessingFailure):
        replay(MatchingRequest.model_validate_json(json.dumps(raw)))


def test_scripted_result_cannot_carry_real_provider_records():
    # Field methods alone are not enough: a scripted result that otherwise replays
    # is rejected once real provider records are attached to it.
    req = example("classic")
    stub = ExtractionRunner(ScriptedExtractor(), parser=local_parser)(req)
    raw = json.loads(matching_request(req, stub).model_dump_json())
    replay(MatchingRequest.model_validate_json(json.dumps(raw)))
    real = json.loads(anthropic_request().model_dump_json())
    raw["extraction_result"]["provider_records"] = real["extraction_result"][
        "provider_records"
    ]
    with pytest.raises(ProcessingFailure):
        replay(MatchingRequest.model_validate_json(json.dumps(raw)))


def test_csv_result_cannot_carry_provider_attempts():
    request = make_request()
    replay(request)
    raw = json.loads(request.model_dump_json())
    real = json.loads(anthropic_request().model_dump_json())["extraction_result"]
    raw["extraction_result"]["attempts"] = real["attempts"]
    with pytest.raises(ProcessingFailure):
        replay(MatchingRequest.model_validate_json(json.dumps(raw)))


# ----- Re-review case 3: attempt outcome vs provider-record status -----------------


def first_attempt_then_ok(kind):
    """Handler whose first attempt fails transiently as `kind`, then succeeds."""
    calls = []
    good = ok(parsed_for("classic"))
    error = dict(type="error", error=dict(type="x"))

    async def handler(req):
        calls.append(req)
        if len(calls) == 1:
            if kind == "server":
                return httpx2.Response(529, json=error)
            if kind == "rate_limit":
                return httpx2.Response(429, json=error, headers={"retry-after": "0"})
            if kind == "connection":
                raise httpx2.ConnectError("x", request=req)
            if kind == "timeout":
                raise httpx2.ReadTimeout("x", request=req)
            if kind == "budget_timeout":
                await asyncio.sleep(1)  # the shortened budget window fires first
        return good(req)

    return handler


@contextlib.contextmanager
def short_first_provider_window():
    """Shorten only the first provider attempt window (<= 30 s) to 0.05 s, so the
    budget's own deadline interrupts the adapter mid-request."""
    original = business_budget.asyncio
    seen = {"n": 0}

    def timeout(delay):
        if delay is not None and delay <= 30:
            seen["n"] += 1
            if seen["n"] == 1:
                return original.timeout(0.05)
        return original.timeout(delay)

    class Shim:
        def __getattr__(self, name):
            return getattr(original, name)

    shim = Shim()
    shim.timeout = timeout
    business_budget.asyncio = shim
    try:
        yield
    finally:
        business_budget.asyncio = original


def history_request(kind, with_correction=False):
    if kind == "budget_timeout":
        with short_first_provider_window():
            return anthropic_request(with_correction, first_attempt_then_ok(kind))
    return anthropic_request(with_correction, first_attempt_then_ok(kind))


HISTORIES = {
    "server": ("server", "server"),
    "rate_limit": ("rate_limit", "rate_limit"),
    "connection": ("connection", "connection"),
    "timeout": ("timeout", "timeout"),
    "budget_timeout": ("timeout", "cancelled"),
}


@pytest.mark.parametrize("with_correction", [False, True])
@pytest.mark.parametrize("kind", sorted(HISTORIES))
def test_legitimate_retry_histories_replay(kind, with_correction):
    request = history_request(kind, with_correction)
    er = request.extraction_result
    assert [
        (a.outcome, r.status)
        for a, r in zip(er.attempts, er.provider_records, strict=True)
    ] == [
        HISTORIES[kind],
        ("completed", "completed"),
    ]
    replay(request)


def set_outcome(value):
    return lambda r: r["attempts"][0].update(outcome=value)


def set_status(value, index=0):
    return lambda r: r["provider_records"][index].update(status=value)


# Each keeps both values inside the allowed vocabularies, so only the explicit
# outcome -> status cross-check can reject it.
TRANSIENT_TAMPERS = {
    ("server", "attempt server->connection"): set_outcome("connection"),
    ("server", "attempt server->timeout"): set_outcome("timeout"),
    ("server", "attempt server->rate_limit"): set_outcome("rate_limit"),
    ("server", "record server->connection"): set_status("connection"),
    ("server", "record server->timeout"): set_status("timeout"),
    ("server", "record server->cancelled"): set_status("cancelled"),
    ("connection", "attempt connection->server"): set_outcome("server"),
    ("rate_limit", "record rate_limit->server"): set_status("server"),
    ("timeout", "attempt timeout->connection"): set_outcome("connection"),
    ("budget_timeout", "record cancelled->server"): set_status("server"),
    ("server", "completed record -> server"): set_status("server", index=1),
}


@pytest.mark.parametrize("with_correction", [False, True])
@pytest.mark.parametrize("case", sorted(TRANSIENT_TAMPERS))
def test_contradictory_transient_classification_is_rejected(case, with_correction):
    kind, _ = case
    raw = json.loads(history_request(kind, with_correction).model_dump_json())
    TRANSIENT_TAMPERS[case](raw["extraction_result"])
    with pytest.raises(ProcessingFailure):
        replay(MatchingRequest.model_validate_json(json.dumps(raw)))


# ----- OpenAI results under the expanded verifier ----------------------------------
# The unchanged OpenAI adapter through the real OpenAI SDK over an httpx mock
# transport: its legitimate histories must still replay in 047 (and 048 below).

OPENAI_HISTORIES = {
    "completed": [("completed", "completed")],
    "server": [("server", "server"), ("completed", "completed")],
    "rate_limit": [("rate_limit", "rate_limit"), ("completed", "completed")],
    "connection": [("connection", "connection"), ("completed", "completed")],
    "timeout": [("timeout", "timeout"), ("completed", "completed")],
    # The budget deadline interrupts the adapter, which keeps its default status.
    "budget_timeout": [("timeout", "failed"), ("completed", "completed")],
}


def openai_first_attempt_then_ok(kind):
    calls = []
    body = transport_response(parsed_for("classic"))
    error = {"error": {"message": "x"}}

    async def handler(req):
        calls.append(req)
        if len(calls) == 1:
            if kind == "server":
                return httpx.Response(503, json=error)
            if kind == "rate_limit":
                return httpx.Response(429, json=error, headers={"retry-after": "0"})
            if kind == "connection":
                raise httpx.ConnectError("x", request=req)
            if kind == "timeout":
                raise httpx.ReadTimeout("x", request=req)
            if kind == "budget_timeout":
                await asyncio.sleep(1)  # the shortened budget window fires first
        return httpx.Response(200, json=body)

    return handler


def openai_request(kind, with_correction=False):
    req = example("classic")
    req = corrected(req) if with_correction else req
    client = AsyncOpenAI(
        api_key="unit-test-secret",
        max_retries=0,
        http_client=httpx.AsyncClient(
            transport=httpx.MockTransport(openai_first_attempt_then_ok(kind))
        ),
    )
    extractor = OpenAIExtractor(openai_settings(), client=client)

    async def go():
        try:
            return await ExtractionRunner(
                extractor, parser=local_parser, budget_factory=no_delay_budget
            ).run(req)
        finally:
            await extractor.close()

    if kind == "budget_timeout":
        with short_first_provider_window():
            result = asyncio.run(go())
    else:
        result = asyncio.run(go())
    return matching_request(req, result)


def assert_openai_history(request, kind, with_correction):
    er = request.extraction_result
    methods = {f.method for f in er.fields}
    assert methods == ({"openai", "correction"} if with_correction else {"openai"})
    assert {a.provider for a in er.attempts} == {"openai"}
    assert [
        (a.outcome, r.status)
        for a, r in zip(er.attempts, er.provider_records, strict=True)
    ] == OPENAI_HISTORIES[kind]


@pytest.mark.parametrize("with_correction", [False, True])
@pytest.mark.parametrize("kind", sorted(OPENAI_HISTORIES))
def test_legitimate_openai_histories_replay(kind, with_correction):
    request = openai_request(kind, with_correction)
    assert_openai_history(request, kind, with_correction)
    assert not replay(request).attempts
