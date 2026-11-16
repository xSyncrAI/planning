"""Separate, credential-free one-shot business sample; no persistent queue."""

import json
import sys

from pydantic import ValidationError

from src.contracts.business import BusinessRequest
from src.workflows.business import BusinessRunner
from src.workflows.business_budget import ProcessingFailure

MAX_INPUT = 1024 * 1024


def main(runner=None):
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT:
            raise ValueError("Input too large")
        request = BusinessRequest.model_validate_json(raw)
    except (ValueError, ValidationError, UnicodeError):
        print('{"error":{"code":"invalid_business_request"}}', file=sys.stderr)
        return 2
    try:
        result = (runner if runner is not None else BusinessRunner())(request)
    except Exception as exc:
        failure = {"code": "business_execution_failed"}
        if isinstance(exc, ProcessingFailure):
            failure.update(
                stage=exc.stage,
                retryable=exc.retryable,
                reason=exc.code,
                attempts=[a.model_dump() for a in exc.attempts],
            )
        print(json.dumps({"error": failure}), file=sys.stderr)
        return 1
    print(result.model_dump_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
