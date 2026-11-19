"""One local matching snapshot on stdin, no model calls or application writes."""

import asyncio
import sys

from src.contracts.matching import MatchingRequest
from src.workflows.matching import MatchingRunner

MAX_INPUT = 32 * 1024 * 1024


def read_request(stream):
    raw = stream.read(MAX_INPUT + 1)
    if len(raw) > MAX_INPUT:
        raise ValueError("input_too_large")
    return MatchingRequest.model_validate_json(raw)


def main():
    try:
        request = read_request(sys.stdin.buffer)
    except Exception:
        print('{"error":{"code":"invalid_matching_request"}}', file=sys.stderr)
        return 2
    try:
        result = asyncio.run(MatchingRunner().run(request))
    except Exception:
        print('{"error":{"code":"matching_failed"}}', file=sys.stderr)
        return 1
    print(result.model_dump_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
