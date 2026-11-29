"""Isolated, provider-free final reconciliation from complete CSV receipts."""

import resource
import sys

from src.contracts.business_transport import (
    MAX_INPUT,
    MAX_OUTPUT,
    canonical,
    fingerprint,
)
from src.contracts.csv_stages import CsvObservation
from src.contracts.large_csv import BatchSnapshot, MatchingReceipt
from src.durable_isolation import isolate
from src.workflows.business_budget import Budget
from src.workflows.csv_mapping import stage_evidence
from src.workflows.csv_stages import CsvStageSession, reconcile


def compute(snapshot, receipts, *, budget=None):
    budget = budget or Budget()
    mapping, evidence = stage_evidence(snapshot)
    session = CsvStageSession(evidence, budget=budget)
    observations = []
    digest = fingerprint(snapshot)
    for receipt in receipts:
        receipt.task.verify_snapshot(snapshot, digest=digest)
        for row in receipt.observations:
            if row.state != "completed":
                raise ValueError("csv_incomplete_observation")
            observations.append(CsvObservation.model_validate_json(row.result_json))
    envelopes = {
        m.identity.case_id: mapping.case_envelope(m.identity.case_id)
        for m in evidence.members
    }
    request = session.reconciliation(tuple(observations), envelopes=envelopes)
    return reconcile(request, budget=budget, envelopes=envelopes)


def main():
    try:
        if sys.platform != "linux":
            raise ValueError("csv_platform_unsupported")
        resource.setrlimit(resource.RLIMIT_AS, (1024 * 1024 * 1024,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (170, 180))
        raw = sys.stdin.buffer.readline(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT or not raw.endswith(b"\n"):
            raise ValueError("csv_input_capacity")
        snapshot = BatchSnapshot.model_validate_json(raw)
        raw = sys.stdin.buffer.readline(MAX_OUTPUT + 1)
        if len(raw) > MAX_OUTPUT or not raw.endswith(b"\n"):
            raise ValueError("csv_receipt_capacity")
        import json

        receipts = [
            MatchingReceipt.model_validate_json(canonical(value))
            for value in json.loads(raw)
        ]
        isolate()
        result = compute(snapshot, receipts)
        print(
            canonical(dict(kind="completed", result=result.model_dump(mode="json"))),
            flush=True,
        )
    except Exception as exc:
        print(
            canonical(
                dict(
                    kind="failed",
                    code="csv_reconciliation_failed",
                    failure_type=type(exc).__name__,
                )
            ),
            flush=True,
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
