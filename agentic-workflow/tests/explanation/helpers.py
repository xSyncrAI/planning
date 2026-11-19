from src.contracts.explanation import ExplanationRequest
from src.workflows.reconciliation import ReconciliationRunner
from tests.reconciliation.helpers import batch


def request(req=None):
    req = req or batch()
    return ExplanationRequest(
        reconciliation_request=req,
        reconciliation_result=ReconciliationRunner()(req),
    )
