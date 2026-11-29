"""CSV-task supervisor. Only this process owns provider/queue capabilities."""

import asyncio
import json
import os
import signal
import sys
import time
from pathlib import Path

from src.contracts.business_transport import MAX_OUTPUT, canonical
from src.contracts.csv_stages import CsvExtractionRequest, CsvObservation
from src.contracts.large_csv import MatchingReceipt
from src.csv_matching_broker import CsvMatchingBroker
from src.large_csv_store import LostCsvLease
from src.workflows.business_budget import Budget
from src.workflows.csv_mapping import stage_evidence
from src.workflows.csv_stages import CsvStageSession


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("csv_duplicate_json_key")
        result[key] = value
    return result


class CsvTaskWorker:
    def __init__(
        self,
        queue,
        *,
        api_key=None,
        allowed_models=(),
        client=None,
        stopping=None,
        heartbeat=None,
        command=None,
        deadline_seconds=180,
        heartbeat_seconds=20,
    ):
        self.queue = queue
        self.last_child_failure = None
        self.last_failure_type = None
        self.api_key, self.allowed_models, self.client = api_key, allowed_models, client
        self.stopping = stopping or asyncio.Event()
        self.heartbeat = heartbeat
        self.deadline_seconds = deadline_seconds
        self.heartbeat_seconds = heartbeat_seconds
        root = str(Path(__file__).resolve().parents[1])
        self.command = command or [
            sys.executable,
            "-I",
            "-c",
            "import sys;sys.path.insert(0,"
            + repr(root)
            + ");from src.csv_child import main;raise SystemExit(main())",
        ]

    async def db(self, function, *args, **kwargs):
        return await asyncio.to_thread(function, *args, **kwargs)

    def verify_receipt(self, receipt, session, mapping, task, broker):
        receipt = MatchingReceipt.model_validate_json(canonical(receipt))
        if receipt.task != task:
            raise ValueError("csv_child_task_mismatch")
        for observation in receipt.observations:
            case = str(observation.case_id)
            if observation.state != "completed":
                raise ValueError("csv_child_incomplete_observation")
            request = CsvExtractionRequest.model_validate_json(observation.request_json)
            if request != session.request(case):
                raise ValueError("csv_child_request_mismatch")
            result = CsvObservation.model_validate_json(observation.result_json)
            if result.request != request:
                raise ValueError("csv_child_result_identity")
            if (
                result.matching.investigation is None
                or result.matching.investigation != broker.finished.get(case)
            ):
                raise ValueError("csv_child_investigation_mismatch")
            session.verify(result, envelope=mapping.case_envelope(case))
        return receipt

    async def execute(self, job):
        started = time.monotonic()
        deadline = started + self.deadline_seconds
        lost = asyncio.Event()
        done = asyncio.Event()
        child = None

        async def renew():
            while not done.is_set():
                try:
                    await asyncio.wait_for(done.wait(), self.heartbeat_seconds)
                    return
                except TimeoutError:
                    pass
                try:
                    await self.db(self.queue.operation, job, "renew")
                    if self.heartbeat:
                        await self.heartbeat()
                except Exception:
                    lost.set()
                    return

        renewal = asyncio.create_task(renew())
        stop_task = asyncio.create_task(self.stopping.wait())
        lost_task = asyncio.create_task(lost.wait())
        protocol = None
        try:
            snapshot, task = await self.db(self.queue.read, job)
            mapping, evidence = await asyncio.to_thread(stage_evidence, snapshot)
            budget = Budget()
            budget.deadline = deadline
            session = await asyncio.to_thread(CsvStageSession, evidence, budget=budget)
            broker = CsvMatchingBroker(
                mapping.case_envelope(str(task.case_ids[0])),
                session,
                self.queue,
                job,
                deadline=deadline,
                api_key=self.api_key,
                allowed_models=self.allowed_models,
                client=self.client,
            )
            if lost.is_set() or self.stopping.is_set():
                return
            child = await asyncio.create_subprocess_exec(
                *self.command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                env={
                    k: v
                    for k, v in os.environ.items()
                    if k in {"PATH", "LANG", "LC_ALL", "SYSTEMROOT"}
                },
                start_new_session=True,
                limit=MAX_OUTPUT + 8192,
            )
            child.stdin.write(
                (
                    snapshot.model_dump_json() + "\n" + task.model_dump_json() + "\n"
                ).encode()
            )
            await child.stdin.drain()

            async def exchange():
                while True:
                    raw = await child.stdout.readline()
                    if not raw or len(raw) > MAX_OUTPUT:
                        raise ValueError("csv_child_output_capacity")
                    message = json.loads(raw, object_pairs_hook=unique_object)
                    if message.get("kind") == "completed":
                        if set(message) != {"kind", "receipt"}:
                            raise ValueError("csv_child_output_shape")
                        receipt = await asyncio.to_thread(
                            self.verify_receipt,
                            message["receipt"],
                            session,
                            mapping,
                            task,
                            broker,
                        )
                        budget.remaining("csv_receipt_commit")
                        await self.db(self.queue.finish, job, receipt)
                        return
                    if message.get("kind") == "failed":
                        self.last_child_failure = {
                            k: message.get(k) for k in ("phase", "failure_type", "code")
                        }
                        raise ValueError("csv_child_execution_failed")
                    if len(raw) > 1024 * 1024:
                        raise ValueError("csv_child_protocol_capacity")
                    reply = await broker.handle(message)
                    child.stdin.write((canonical(reply) + "\n").encode())
                    await child.stdin.drain()

            protocol = asyncio.create_task(exchange())
            remaining = max(0, deadline - time.monotonic())
            complete, _ = await asyncio.wait(
                (protocol, stop_task, lost_task),
                timeout=remaining,
                return_when=asyncio.FIRST_COMPLETED,
            )
            if protocol in complete:
                await protocol
            elif lost_task not in complete:
                await self.db(
                    self.queue.fail,
                    job,
                    "worker_interrupted"
                    if self.stopping.is_set()
                    else "deadline_exhausted",
                    retryable=self.stopping.is_set(),
                )
        except LostCsvLease:
            pass
        except Exception as exc:
            self.last_failure_type = type(exc).__name__
            if not lost.is_set():
                try:
                    await self.db(self.queue.fail, job, "csv_stage_execution_failed")
                except Exception:
                    pass
        finally:
            done.set()
            if protocol:
                protocol.cancel()
            for waiting in (renewal, stop_task, lost_task):
                waiting.cancel()
            if child is not None:
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    await asyncio.wait_for(child.wait(), 2)
                except TimeoutError:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    await child.wait()
            await asyncio.gather(
                *(
                    t
                    for t in (protocol, renewal, stop_task, lost_task)
                    if t is not None
                ),
                return_exceptions=True,
            )


class CsvReconciliationWorker:
    def __init__(
        self,
        queue,
        *,
        stopping=None,
        heartbeat=None,
        command=None,
        heartbeat_seconds=20,
    ):
        self.queue = queue
        self.stopping = stopping or asyncio.Event()
        self.heartbeat = heartbeat
        self.heartbeat_seconds = heartbeat_seconds
        root = str(Path(__file__).resolve().parents[1])
        self.command = command or [
            sys.executable,
            "-I",
            "-c",
            "import sys;sys.path.insert(0,"
            + repr(root)
            + ");from src.csv_reconcile_child import main;raise SystemExit(main())",
        ]
        self.last_child_failure = None

    async def db(self, function, *args, **kwargs):
        return await asyncio.to_thread(function, *args, **kwargs)

    async def execute(self, job):
        from src.contracts.business_transport import fingerprint
        from src.contracts.large_csv import BatchOutcome
        from src.csv_reconcile_child import compute

        started = time.monotonic()
        child = None
        done = asyncio.Event()
        lost = asyncio.Event()

        async def renew():
            while not done.is_set():
                try:
                    await asyncio.wait_for(done.wait(), self.heartbeat_seconds)
                    return
                except TimeoutError:
                    pass
                try:
                    await self.db(self.queue.reconciliation_operation, job, "renew")
                    if self.heartbeat:
                        await self.heartbeat()
                except Exception:
                    lost.set()
                    return

        renewal = asyncio.create_task(renew())
        stop = asyncio.create_task(self.stopping.wait())
        loss = asyncio.create_task(lost.wait())
        task = None
        try:
            snapshot, receipts, attempts = await self.db(
                self.queue.read_reconciliation, job
            )
            child = await asyncio.create_subprocess_exec(
                *self.command,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL,
                env={
                    k: v
                    for k, v in os.environ.items()
                    if k in {"PATH", "LANG", "LC_ALL", "SYSTEMROOT"}
                },
                start_new_session=True,
                limit=MAX_OUTPUT + 8192,
            )

            async def execute():
                child.stdin.write(
                    (
                        snapshot.model_dump_json()
                        + "\n"
                        + canonical([r.model_dump(mode="json") for r in receipts])
                        + "\n"
                    ).encode()
                )
                await child.stdin.drain()
                child.stdin.close()
                raw = await child.stdout.readline()
                if len(raw) > MAX_OUTPUT:
                    raise ValueError("csv_output_capacity")
                response = json.loads(raw, object_pairs_hook=unique_object)
                if response.get("kind") != "completed":
                    self.last_child_failure = {
                        k: response.get(k) for k in ("code", "failure_type")
                    }
                    raise ValueError("csv_reconciliation_failed")
                # Independent supervisor replay, with the same absolute execution
                # deadline. No completed result is trusted merely for its hash.
                verification_budget = Budget()
                verification_budget.deadline = started + 180
                actual = await asyncio.to_thread(
                    compute, snapshot, receipts, budget=verification_budget
                )
                if actual.model_dump(mode="json") != response["result"]:
                    raise ValueError("csv_child_fact_mismatch")
                if time.monotonic() - started >= 180:
                    raise ValueError("deadline_exhausted")
                outcome = BatchOutcome.model_validate_json(
                    canonical(
                        dict(
                            organization_id=str(snapshot.organization_id),
                            batch_id=str(snapshot.batch_id),
                            snapshot_id=str(snapshot.snapshot_id),
                            snapshot_fingerprint=fingerprint(snapshot),
                            receipt_fingerprints=[fingerprint(r) for r in receipts],
                            case_ids=list(actual.case_ids),
                            result_json=actual.model_dump_json(),
                            provider_attempts=attempts,
                        )
                    )
                )
                outcome.verify_membership(snapshot, receipts)
                await self.db(self.queue.finish_reconciliation, job, outcome)

            task = asyncio.create_task(execute())
            complete, _ = await asyncio.wait(
                (task, stop, loss),
                timeout=max(0, 180 - (time.monotonic() - started)),
                return_when=asyncio.FIRST_COMPLETED,
            )
            if task in complete:
                await task
            elif loss not in complete:
                await self.db(
                    self.queue.reconciliation_operation,
                    job,
                    "fail",
                    dict(
                        code="worker_interrupted"
                        if self.stopping.is_set()
                        else "deadline_exhausted",
                        retryable=self.stopping.is_set(),
                    ),
                )
        except LostCsvLease:
            pass
        except Exception:
            if not lost.is_set():
                try:
                    await self.db(
                        self.queue.reconciliation_operation,
                        job,
                        "fail",
                        dict(code="csv_reconciliation_failed", retryable=False),
                    )
                except Exception:
                    pass
        finally:
            done.set()
            for waiting in (task, renewal, stop, loss):
                if waiting:
                    waiting.cancel()
            if child is not None:
                try:
                    os.killpg(child.pid, signal.SIGTERM)
                except ProcessLookupError:
                    pass
                try:
                    await asyncio.wait_for(child.wait(), 2)
                except TimeoutError:
                    try:
                        os.killpg(child.pid, signal.SIGKILL)
                    except ProcessLookupError:
                        pass
                    await child.wait()
            await asyncio.gather(
                *(t for t in (task, renewal, stop, loss) if t is not None),
                return_exceptions=True,
            )
