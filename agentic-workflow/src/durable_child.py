"""Credential-free bounded subprocess protocol. No queue/database imports."""

import asyncio
import sys

from src.contracts.business_transport import MAX_INPUT as BUSINESS_MAX_INPUT
from src.contracts.business_v2 import BusinessChildSuccessV2, BusinessSubmissionV2
from src.contracts.business_v3 import BusinessSubmissionV3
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
    from src.stage_progress import Reporter

    reporter = Reporter() if "--progress" in sys.argv else None
    try:
        raw = sys.stdin.buffer.readline(BUSINESS_MAX_INPUT + 1)
        if len(raw) > BUSINESS_MAX_INPUT:
            raise ValueError
        import json

        try:
            version = json.loads(raw).get("transport_version")
            live = version in {"durable-business-v3", "durable-business-v4"}
        except json.JSONDecodeError:
            live = False
        if not live:
            # Legacy one-shot callers close stdin and may send pretty JSON.
            raw += sys.stdin.buffer.read(BUSINESS_MAX_INPUT + 1 - len(raw))
            if len(raw) > BUSINESS_MAX_INPUT:
                raise ValueError
        if live:
            from src.contracts.business_v4 import BusinessSubmissionV4
            from src.extraction_proxy import ExtractionProxy
            from src.matching_proxy import MatchingProxy
            from src.workflows.pdf_pipeline import PdfPipeline

            pdf = version == "durable-business-v4"
            request = (
                BusinessSubmissionV4 if pdf else BusinessSubmissionV3
            ).model_validate_json(raw)
            if runner is not None:
                result = runner(request)
            else:
                from src.durable_isolation import isolate
                from src.matching_session import nonparticipating  # noqa: F401
                from src.workflows.matching_tools import EvidenceTools  # noqa: F401

                pipeline = (
                    PdfPipeline(ExtractionProxy(), progress=reporter)
                    if pdf
                    else BusinessPipeline(
                        investigator=MatchingProxy(), progress=reporter
                    )
                )

                async def isolated():
                    # Event-loop/socketpair and default executor are established
                    # before TSYNC forbids new files and network capabilities.
                    await asyncio.to_thread(lambda: None)
                    try:
                        isolate()
                    except RuntimeError as exc:
                        raise ProcessingFailure(str(exc), "match") from None
                    return await pipeline.run(request)

                result = asyncio.run(isolated())
            print(
                json.dumps(
                    dict(kind="completed", result=result.model_dump(mode="json"))
                ),
                flush=True,
            )
            return 0
        if json.loads(raw).get("transport_version") == "durable-business-v2":
            request = BusinessSubmissionV2.model_validate_json(raw)
            result = (runner or BusinessPipeline(progress=reporter))(request)
            output = BusinessChildSuccessV2(result=result)
        else:
            if len(raw) > MAX_INPUT:
                raise ValueError
            request = RunSubmission.model_validate_json(raw)
            result = (runner or BusinessRunner())(request.input)
            output = ChildSuccess(kind="completed", result=result)
    except Exception as exc:
        if reporter:
            reporter.fail()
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
