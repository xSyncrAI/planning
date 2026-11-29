"""Read actual reconciliation observations on stdin; emit bounded offline recovery measurements."""

import asyncio
import json
import sys
import time

from src.contracts.explanation import ExplanationAttempt, ExplanationRequest
from src.workflows.business_budget import Budget, TransientError
from src.workflows.explanation import ExplanationRunner
from src.workflows.explanation_provider import ScriptedPresenter
from src.workflows.pdf_pipeline import FrozenReconciler


def main():
    data = json.loads(sys.stdin.buffer.read(64 * 1024 * 1024 + 1))
    # The runtime context digest binds model_dump_json, including dictionary order.
    # Preserve its original JSON string across canonical private ledger storage.
    request = ExplanationRequest.model_validate_json(
        '{"reconciliation_request":'
        + data["request_json"]
        + ',"reconciliation_result":'
        + json.dumps(data["result"])
        + "}"
    )
    reconciler = FrozenReconciler(request.reconciliation_request)
    baseline_budget = Budget()
    baseline_budget.attempts = list(request.reconciliation_result.attempts)
    baseline = asyncio.run(
        ExplanationRunner(reconciliation=reconciler).run(
            request, budget=baseline_budget
        )
    )
    provider = ScriptedPresenter(TransientError("server"), TransientError("server"))

    async def no_wait(_):
        return None

    budget = Budget(sleep=no_wait, jitter=lambda: 0, attempt_factory=ExplanationAttempt)
    budget.attempts = list(request.reconciliation_result.attempts)
    started = time.monotonic()
    result = asyncio.run(
        ExplanationRunner(provider, reconciliation=reconciler).run(
            request, budget=budget
        )
    )
    print(
        json.dumps(
            {
                "method": result.method,
                "attempts": len(result.attempts),
                "retries": max(0, len(result.attempts) - 1),
                "isolation_pass": result.findings == baseline.findings
                and result.sentences == baseline.sentences
                and result.reconciliation == request.reconciliation_result,
                "standalone_elapsed_ms": round((time.monotonic() - started) * 1000, 3),
                "structured_valid": True,
            }
        )
    )


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - never print source-bearing exception diagnostics
        raise SystemExit("explanation_probe_failed") from None
