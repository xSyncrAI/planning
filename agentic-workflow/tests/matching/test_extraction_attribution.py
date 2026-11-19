"""047 replay: extraction attribution must agree across field methods, attempts and
provider records (xSyncrAI-070 review finding 2). Offline; mock transport only."""

import json

import httpx2
import pytest

from src.contracts.extraction import Correction
from src.contracts.matching import MatchingRequest
from src.workflows.business_budget import ProcessingFailure
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_scripted import ScriptedExtractor
from src.workflows.matching import MatchingRunner
from tests.extraction.helpers import uid
from tests.extraction.test_anthropic_provider import (
    anthropic_run,
    example,
    matching_request,
    ok,
    parsed_for,
)
from tests.extraction.test_pdf import local_parser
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
