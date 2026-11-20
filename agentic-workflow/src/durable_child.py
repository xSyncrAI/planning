"""Credential-free bounded subprocess protocol. No queue/database imports."""

import sys

from src.contracts.business_transport import MAX_INPUT as BUSINESS_MAX_INPUT
from src.contracts.business_v2 import BusinessChildSuccessV2, BusinessSubmissionV2
from src.contracts.durable import (
    MAX_INPUT,
    ChildFailure,
    ChildSuccess,
    Observations,
    RunSubmission,
)
from src.workflows.business import BusinessRunner
from src.workflows.business_budget import ProcessingFailure
from src.workflows.business_pipeline import BusinessPipeline


def main(runner=None):
    try:
        raw = sys.stdin.buffer.read(BUSINESS_MAX_INPUT + 1)
        if len(raw) > BUSINESS_MAX_INPUT:
            raise ValueError
        import json

        if json.loads(raw).get("transport_version") == "durable-business-v2":
            request = BusinessSubmissionV2.model_validate_json(raw)
            result = (runner or BusinessPipeline())(request)
            output = BusinessChildSuccessV2(result=result)
        else:
            if len(raw) > MAX_INPUT:
                raise ValueError
            request = RunSubmission.model_validate_json(raw)
            result = (runner or BusinessRunner())(request.input)
            output = ChildSuccess(kind="completed", result=result)
    except Exception as exc:
        code = "business_execution_failed"
        retryable = False
        observations = Observations()
        if isinstance(exc, ProcessingFailure):
            code = exc.code
            retryable = exc.retryable and code in {
                "provider_unavailable",
                "retry_wait_exceeds_deadline",
                "transient_evidence_failure",
            }
            observations = Observations(complete=True, attempts=exc.attempts)
        output = ChildFailure(
            kind="failed", code=code, retryable=retryable, observations=observations
        )
    print(output.model_dump_json(), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
