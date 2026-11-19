"""Generate runtime-only envelopes, never labels or expected prose."""

from pathlib import Path

from src.contracts.explanation import ExplanationRequest
from src.contracts.reconciliation import ReconciliationRequest
from src.workflows.reconciliation import ReconciliationRunner
from tests.reconciliation.helpers import batch, invoice


def main():
    root = Path(__file__).resolve().parents[2] / "examples"
    out = root / "explanation"
    out.mkdir(exist_ok=True)
    cases = {
        name: ReconciliationRequest.model_validate_json(
            (root / "reconciliation" / f"{name}-request.json").read_bytes()
        )
        for name in ("clean", "cumulative", "uncertain", "duplicate")
    }
    cases["discrepancy"] = batch(
        [invoice(unit_price="11", line_amount="22", invoice_total="22")]
    )
    for name, req in cases.items():
        envelope = ExplanationRequest(
            reconciliation_request=req,
            reconciliation_result=ReconciliationRunner()(req),
        )
        (out / f"{name}-request.json").write_text(
            envelope.model_dump_json(indent=2) + "\n"
        )


if __name__ == "__main__":
    main()
