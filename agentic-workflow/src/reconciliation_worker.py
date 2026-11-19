"""One bounded local batch on stdin; no model calls or application writes."""

import asyncio
import sys

from src.contracts.reconciliation import MAX_BYTES, ReconciliationRequest
from src.workflows.business_budget import Budget
from src.workflows.reconciliation import ReconciliationRunner


def read_request(stream):
    raw = stream.read(MAX_BYTES + 1)
    if len(raw) > MAX_BYTES:
        raise ValueError("input_too_large")
    return ReconciliationRequest.model_validate_json(raw)


def main():
    budget = Budget()
    try:
        request = read_request(sys.stdin.buffer)
        budget.remaining("read_request")
    except Exception:
        print('{"error":{"code":"invalid_reconciliation_request"}}', file=sys.stderr)
        return 2
    try:
        result = asyncio.run(ReconciliationRunner().run(request, budget=budget))
        output = result.model_dump_json()
        if len(output.encode()) > MAX_BYTES:
            raise ValueError("output_too_large")
        budget.remaining("emit_result")
    except Exception:
        print('{"error":{"code":"reconciliation_failed"}}', file=sys.stderr)
        return 1
    print(output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
