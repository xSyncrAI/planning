"""One bounded real application envelope; no queue, credentials or business writes."""

import sys

from src.contracts.business_transport import MAX_INPUT
from src.contracts.business_v2 import BusinessSubmissionV2
from src.workflows.business_pipeline import BusinessPipeline


def main():
    try:
        raw = sys.stdin.buffer.read(MAX_INPUT + 1)
        if len(raw) > MAX_INPUT:
            raise ValueError
        request = BusinessSubmissionV2.model_validate_json(raw)
        result = BusinessPipeline()(request)
    except Exception:
        print(
            '{"error":{"code":"invalid_business_mapping_or_result"}}', file=sys.stderr
        )
        return 1
    print(result.model_dump_json())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
