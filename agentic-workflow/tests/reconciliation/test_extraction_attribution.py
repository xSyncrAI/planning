"""048 replay: reconciliation re-verifies extraction attribution through 047's
evidence check (xSyncrAI-070 review finding 2). Offline; mock transport only."""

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
    TAMPERS,
    anthropic_request,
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
