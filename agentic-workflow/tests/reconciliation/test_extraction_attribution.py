"""048 replay: reconciliation re-verifies extraction attribution through 047's
evidence check (xSyncrAI-070 review finding 2), and still accepts legitimate
Anthropic and OpenAI histories. Offline; mock transports only."""

import asyncio
import json

import pytest

from src.contracts.matching import MatchingRequest
from src.contracts.reconciliation import Entry, ReconciliationRequest
from src.workflows.business_budget import ProcessingFailure
from src.workflows.matching import MatchingRunner
from src.workflows.reconciliation import ReconciliationRunner
from tests.extraction.test_pdf import local_parser
from tests.matching.test_extraction_attribution import (
    HISTORIES,
    OPENAI_HISTORIES,
    TAMPERS,
    TRANSIENT_TAMPERS,
    anthropic_request,
    assert_openai_history,
    history_request,
    openai_request,
    retry_then_ok,
)


def batch(matching, matched):
    identity = matching.extraction_request.identity
    return ReconciliationRequest(
        organization_id=identity.organization_id,
        batch_id=identity.snapshot_id,
        snapshot_id=identity.snapshot_id,
        batch_context_version=identity.batch_context_version,
        registry_complete=True,
        entries=(Entry(matching_request=matching, matching_result=matched),),
    )


def reconcile(request):
    return asyncio.run(ReconciliationRunner(parser=local_parser).run(request))


@pytest.mark.parametrize("with_correction", [False, True])
def test_legitimate_anthropic_results_reconcile(with_correction):
    matching = anthropic_request(with_correction)
    result = reconcile(batch(matching, MatchingRunner(parser=local_parser)(matching)))
    assert not result.attempts and not result.production_eligible


def test_supported_retry_history_reconciles():
    matching = anthropic_request(handler=retry_then_ok())
    reconcile(batch(matching, MatchingRunner(parser=local_parser)(matching)))


@pytest.mark.parametrize("with_correction", [False, True])
@pytest.mark.parametrize("tamper", sorted(TAMPERS))
def test_tampered_attempt_attribution_is_rejected(tamper, with_correction):
    matching = anthropic_request(with_correction)
    matched = MatchingRunner(parser=local_parser)(matching)  # from the honest input
    raw = json.loads(matching.model_dump_json())
    TAMPERS[tamper](raw["extraction_result"])
    tampered = MatchingRequest.model_validate_json(json.dumps(raw))
    with pytest.raises(ProcessingFailure):
        reconcile(batch(tampered, matched))


# ----- Re-review case 3: attempt outcome vs provider-record status -----------------


@pytest.mark.parametrize("with_correction", [False, True])
@pytest.mark.parametrize("kind", sorted(HISTORIES))
def test_legitimate_retry_histories_reconcile(kind, with_correction):
    matching = history_request(kind, with_correction)
    reconcile(batch(matching, MatchingRunner(parser=local_parser)(matching)))


@pytest.mark.parametrize("with_correction", [False, True])
@pytest.mark.parametrize("case", sorted(TRANSIENT_TAMPERS))
def test_contradictory_transient_classification_is_rejected(case, with_correction):
    kind, _ = case
    matching = history_request(kind, with_correction)
    matched = MatchingRunner(parser=local_parser)(matching)  # from the honest input
    raw = json.loads(matching.model_dump_json())
    TRANSIENT_TAMPERS[case](raw["extraction_result"])
    tampered = MatchingRequest.model_validate_json(json.dumps(raw))
    with pytest.raises(ProcessingFailure):
        reconcile(batch(tampered, matched))


# ----- OpenAI results under the expanded verifier ----------------------------------


@pytest.mark.parametrize("with_correction", [False, True])
@pytest.mark.parametrize("kind", sorted(OPENAI_HISTORIES))
def test_legitimate_openai_histories_reconcile(kind, with_correction):
    matching = openai_request(kind, with_correction)
    assert_openai_history(matching, kind, with_correction)
    result = reconcile(batch(matching, MatchingRunner(parser=local_parser)(matching)))
    assert not result.attempts and not result.production_eligible
