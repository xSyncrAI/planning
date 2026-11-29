"""Credential-free Linux child for bounded CSV matching tasks."""

import asyncio
import resource
import sys

from src.contracts.business_transport import MAX_INPUT, canonical
from src.contracts.large_csv import BatchSnapshot, MatchingReceipt, MatchingTask
from src.durable_isolation import isolate
from src.matching_proxy import MatchingProxy
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.csv_mapping import stage_evidence
from src.workflows.csv_stages import CsvStageSession, csv_tools

PHASE = "input"


async def execute(snapshot, task):
    global PHASE
    # Warm the event loop and IPC reader before the process-wide seccomp policy.
    await asyncio.to_thread(lambda: None)
    PHASE = "isolation"
    isolate()
    budget = Budget()
    budget.provider_limit = snapshot.configuration.matching.limits.batch_requests
    PHASE = "mapping"
    mapping, evidence = stage_evidence(snapshot)
    PHASE = "source"
    session = CsvStageSession(evidence, budget=budget)
    proxy = MatchingProxy()
    observations = []
    for case in task.case_ids:
        case = str(case)
        budget.remaining("csv_matching")
        request = session.request(case)
        extracted = session.extract(request)
        tools = csv_tools(session, request, extracted)
        envelope = mapping.case_envelope(case)
        PHASE = "provider"
        record = await proxy(tools, envelope, budget)
        PHASE = "result"
        result = session.observe(case, investigation=record)
        session.verify(result, envelope=envelope)
        observations.append(
            dict(
                case_id=case,
                state="completed",
                request_json=request.model_dump_json(),
                result_json=result.model_dump_json(),
                error_code=None,
            )
        )
    PHASE = "receipt"
    return MatchingReceipt.model_validate_json(
        canonical(dict(task=task.model_dump(mode="json"), observations=observations))
    )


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
        raw = sys.stdin.buffer.readline(8193)
        if len(raw) > 8192 or not raw.endswith(b"\n"):
            raise ValueError("csv_task_capacity")
        task = MatchingTask.model_validate_json(raw)
        task.verify_snapshot(snapshot)
        receipt = asyncio.run(execute(snapshot, task))
        print(
            canonical(dict(kind="completed", receipt=receipt.model_dump(mode="json"))),
            flush=True,
        )
        return 0
    except Exception as exc:
        code = (
            exc.code
            if isinstance(exc, ProcessingFailure)
            else "csv_stage_execution_failed"
        )
        print(
            canonical(
                dict(
                    kind="failed",
                    code=code,
                    retryable=False,
                    phase=PHASE,
                    failure_type=type(exc).__name__,
                )
            ),
            flush=True,
        )
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
