"""Lease supervisor; graph work never holds its connection or event loop."""

import asyncio
import json
import os
import signal
import sys
import time
from uuid import uuid4

from src.config import Settings
from src.contracts.business_transport import (
    MAX_INPUT as BUSINESS_MAX_INPUT,
)
from src.contracts.business_transport import (
    MAX_OUTPUT as BUSINESS_MAX_OUTPUT,
)
from src.contracts.business_transport import (
    canonical,
)
from src.contracts.business_v2 import (
    BusinessChildSuccessV2,
    BusinessSubmissionV2,
    validate_business_identity,
)
from src.contracts.durable import (
    MAX_INPUT,
    MAX_OUTPUT,
    ChildFailure,
    ChildSuccess,
    Observations,
    RunSubmission,
)
from src.durable_config import database_file
from src.durable_store import DurableStore
from src.workflows.business import validate_result


class Worker:
    def __init__(
        self,
        store,
        *,
        command=None,
        heartbeat_seconds=20,
        deadline_seconds=180,
        business_enabled=False,
        csv_enabled=False,
        matching_enabled=False,
        matching_api_key=None,
        matching_allowed_models=(),
        matching_client=None,
        extraction_enabled=False,
        extraction_api_key=None,
        extraction_allowed_models=(),
        extraction_client=None,
        extraction_parser=None,
    ):
        self.store = store
        self.csv_enabled = csv_enabled
        self.csv_turn = True
        self.extraction_enabled = extraction_enabled
        self.extraction_api_key = extraction_api_key
        self.extraction_allowed_models = extraction_allowed_models
        self.extraction_client = extraction_client
        self.extraction_parser = extraction_parser
        self.business_enabled = business_enabled
        self.matching_enabled = matching_enabled
        self.matching_api_key = matching_api_key
        self.matching_allowed_models = matching_allowed_models
        self.matching_client = matching_client
        self.id = uuid4()
        self.stopping = asyncio.Event()
        self.command = command or [sys.executable, "-I", "-m", "src.durable_child"]
        # -I excludes cwd; use a fixed bootstrap path with no user code/config.
        if command is None:
            from pathlib import Path

            root = str(Path(__file__).resolve().parents[1])
            self.command = [
                sys.executable,
                "-I",
                "-c",
                "import sys;sys.path.insert(0,"
                + repr(root)
                + ");from src.durable_child import main;raise SystemExit(main())",
            ]
        self.heartbeat_seconds = heartbeat_seconds
        self.deadline_seconds = deadline_seconds

    async def db(self, method, *args, **kw):
        return await asyncio.to_thread(method, *args, **kw)

    async def verify_business(self, request, result, job, started, stop):
        from src.workflows.business_budget import Budget, ProcessingFailure
        from src.workflows.business_pipeline import BusinessPipeline

        budget = Budget()
        budget.deadline = started + self.deadline_seconds
        investigator = None
        if request.transport_version == "durable-business-v3":
            from src.matching_session import RecordedInvestigator

            investigator = RecordedInvestigator(
                result.investigations, result.provider_attempts
            )
        if request.transport_version == "durable-business-v4":
            from src.workflows.pdf_pipeline import PdfPipeline, RecordedExtractor

            pipeline = PdfPipeline(
                RecordedExtractor(result.extractions, result.provider_attempts)
            )
        else:
            pipeline = BusinessPipeline(investigator=investigator)
        verification = asyncio.create_task(pipeline.run(request, budget=budget))
        try:
            while not verification.done():
                remaining = self.deadline_seconds - (time.monotonic() - started)
                if remaining <= 0:
                    raise ValueError("business_verification_deadline")
                done, _ = await asyncio.wait(
                    (verification, stop),
                    timeout=min(self.heartbeat_seconds, remaining),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if stop in done:
                    return False
                await self.heartbeat()
                if not await self.db(
                    self.store.fenced,
                    "renew",
                    job,
                    progress=json.dumps({"stage": "validating"}),
                ):
                    return False
            if await verification != result:
                raise ValueError("business_child_fact_mismatch")
            return True
        except ProcessingFailure as exc:
            raise ValueError("business_verification_failed") from exc
        finally:
            verification.cancel()
            await asyncio.gather(verification, return_exceptions=True)

    async def execute(self, job):
        started = time.monotonic()
        pdf = job["input_payload"].get("transport_version") == "durable-business-v4"
        assisted = (
            pdf
            or job["input_payload"].get("transport_version") == "durable-business-v3"
        )
        business = (
            assisted
            or job["input_payload"].get("transport_version") == "durable-business-v2"
        )
        input_limit = BUSINESS_MAX_INPUT if business else MAX_INPUT
        output_limit = BUSINESS_MAX_OUTPUT if business else MAX_OUTPUT
        try:
            if business and not self.business_enabled:
                raise ValueError("business_executor_disabled")
            from src.contracts.business_v3 import BusinessSubmissionV3

            if pdf and not self.extraction_enabled:
                raise ValueError("extraction_executor_disabled")
            if assisted and not pdf and not self.matching_enabled:
                raise ValueError("matching_executor_disabled")
            from src.contracts.business_v4 import BusinessSubmissionV4

            request = (
                BusinessSubmissionV4
                if pdf
                else BusinessSubmissionV3
                if assisted
                else BusinessSubmissionV2
                if business
                else RunSubmission
            ).model_validate_json(json.dumps(job["input_payload"]))
        except (ValueError, TypeError):
            await self.db(
                self.store.fenced,
                "fail",
                job,
                error="invalid_business_request",
                retryable=False,
            )
            return
        raw = (canonical(request) if business else request.canonical()).encode()
        if len(raw) > input_limit:
            await self.db(
                self.store.fenced,
                "fail",
                job,
                error="invalid_business_request",
                retryable=False,
            )
            return
        # Strip secrets/config from the subprocess environment; no shell invocation.
        env = {
            k: v
            for k, v in os.environ.items()
            if k in {"PATH", "LANG", "LC_ALL", "SYSTEMROOT"}
        }
        telemetry = (
            business
            and hasattr(self.store, "progress_ready")
            and await self.db(self.store.progress_ready)
        )
        child = await asyncio.create_subprocess_exec(
            *self.command,
            *(["--progress"] if telemetry else []),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            start_new_session=True,
            limit=output_limit + 1024,
        )

        async def bounded(stream, limit):
            data = bytearray()
            while chunk := await stream.read(65536):
                data.extend(chunk)
                if len(data) > limit:
                    raise ValueError("child_output_limit")
            return bytes(data)

        from src.stage_progress import Tracker

        tracker = Tracker(request) if business else None

        last_flush = 0.0
        last_stage = None
        child_sequence = 0

        async def record_progress(message):
            nonlocal last_flush, last_stage
            stages = tracker.accept(message)
            key = (message["stage"], message["state"])
            current = time.monotonic()
            if key == last_stage and current - last_flush < 1:
                return
            last_stage, last_flush = key, current
            if not await self.db(
                self.store.record_progress, job, tracker.sequence, stages
            ):
                raise ValueError("progress_lease_lost")

        async def exchange():
            nonlocal child_sequence
            child.stdin.write(raw + (b"\n" if assisted else b""))
            await child.stdin.drain()
            if not assisted:
                child.stdin.close()
                if not business:
                    stdout, stderr = await asyncio.gather(
                        bounded(child.stdout, output_limit + 1024),
                        bounded(child.stderr, 16384),
                    )
                else:
                    errors = asyncio.create_task(bounded(child.stderr, 16384))
                    try:
                        while True:
                            line = await child.stdout.readline()
                            if not line or len(line) > output_limit:
                                raise ValueError("business_child_output_capacity")
                            message = json.loads(line)
                            if message.get("kind") == "progress":
                                if len(line) > 4096:
                                    raise ValueError("progress_frame_capacity")
                                await record_progress(message)
                                continue
                            if message.get("kind") not in {"completed", "failed"}:
                                raise ValueError("invalid_business_child_frame")
                            stdout = line
                            if await child.stdout.read(1):
                                raise ValueError("business_extra_child_output")
                            break
                        stderr = await errors
                    finally:
                        errors.cancel()
                        await asyncio.gather(errors, return_exceptions=True)
            else:
                if pdf:
                    from src.extraction_broker import MAX_FRAME, ExtractionBroker

                    broker = ExtractionBroker(
                        request,
                        self.store,
                        job,
                        deadline=started + self.deadline_seconds,
                        api_key=self.extraction_api_key,
                        allowed_models=self.extraction_allowed_models,
                        client=self.extraction_client,
                        **(
                            {"parser": self.extraction_parser}
                            if self.extraction_parser
                            else {}
                        ),
                    )
                else:
                    from src.matching_broker import MAX_FRAME, MatchingBroker

                    broker = MatchingBroker(
                        request,
                        self.store,
                        job,
                        deadline=started + self.deadline_seconds,
                        api_key=self.matching_api_key,
                        allowed_models=self.matching_allowed_models,
                        client=self.matching_client,
                    )
                errors = asyncio.create_task(bounded(child.stderr, 16384))
                try:
                    while True:
                        line = await child.stdout.readline()
                        if not line or len(line) > output_limit:
                            raise ValueError("matching_child_output_capacity")
                        message = json.loads(line)
                        if message.get("kind") in {"completed", "failed"}:
                            if message["kind"] == "completed":
                                result = message["result"]
                                if result.get(
                                    "provider_attempts"
                                ) != broker.dispatches or {
                                    str(
                                        r.document_id if pdf else r.case_id
                                    ): r.model_dump(mode="json")
                                    for r in broker.finished.values()
                                } != {
                                    r["document_id" if pdf else "case_id"]: r
                                    for r in result.get(
                                        "extractions" if pdf else "investigations", []
                                    )
                                }:
                                    raise ValueError("matching_broker_result_mismatch")
                            stdout = line
                            child.stdin.close()
                            if await child.stdout.read(1):
                                raise ValueError("matching_extra_child_output")
                            break
                        if len(line) > MAX_FRAME:
                            raise ValueError("matching_protocol_capacity")
                        if message.get("kind") == "progress":
                            if (
                                len(line) > 4096
                                or pdf
                                and message.get("stage") == "extraction"
                            ):
                                raise ValueError("invalid_progress_frame")
                            # PDF and child frames share an ordered sequence.
                            if pdf:
                                from src.contracts.progress import StageFrame

                                parsed_frame = StageFrame.model_validate(message)
                                if parsed_frame.sequence <= child_sequence:
                                    raise ValueError("out_of_order_child_progress")
                                child_sequence = parsed_frame.sequence
                                message["sequence"] = tracker.sequence + 1
                            await record_progress(message)
                            continue
                        if pdf and telemetry:
                            from src.contracts.progress import StageFrame

                            total = len(tracker.documents)
                            failed = sum(
                                r.state != "completed" for r in broker.finished.values()
                            )
                            await record_progress(
                                StageFrame(
                                    sequence=tracker.sequence + 1,
                                    stage="extraction",
                                    state="running",
                                    completed=len(broker.finished) - failed,
                                    failed=failed,
                                    total=total,
                                ).model_dump(mode="json")
                            )
                        response = await broker.handle(message)
                        if pdf and telemetry:
                            count = len(broker.finished)
                            failed = sum(
                                r.state != "completed" for r in broker.finished.values()
                            )
                            await record_progress(
                                StageFrame(
                                    sequence=tracker.sequence + 1,
                                    stage="extraction",
                                    state=("failed" if failed else "completed")
                                    if count == total
                                    else "running",
                                    completed=count - failed,
                                    failed=failed,
                                    total=total,
                                ).model_dump(mode="json")
                            )
                        encoded = canonical(response).encode()
                        if len(encoded) > MAX_FRAME:
                            raise ValueError("matching_protocol_response_capacity")
                        child.stdin.write(encoded + b"\n")
                        await child.stdin.drain()
                    stderr = await errors
                finally:
                    errors.cancel()
                    await asyncio.gather(errors, return_exceptions=True)
            await child.wait()
            if stderr or child.returncode:
                raise ValueError("child_execution_failed")
            return stdout

        async def signal_group(sig):
            try:
                os.killpg(child.pid, sig)
            except ProcessLookupError:
                pass
            except PermissionError:
                # On macOS an exiting/reaped group can report EPERM before
                # asyncio processes its exit notification. Only tolerate it
                # after proving our child exited; a live inaccessible child
                # remains an error, never a successful cleanup claim.
                await asyncio.wait_for(asyncio.shield(child.wait()), 0.1)

        task = asyncio.create_task(exchange())
        stop = asyncio.create_task(self.stopping.wait())
        failure = None
        try:
            owned = await self.db(
                self.store.fenced,
                "renew",
                job,
                progress=json.dumps({"stage": "executing"}),
            )
            if not owned:
                return
            while True:
                remaining = self.deadline_seconds - (time.monotonic() - started)
                if remaining <= 0:
                    failure = "deadline_exhausted"
                    break
                done, _ = await asyncio.wait(
                    (task, stop),
                    timeout=min(self.heartbeat_seconds, remaining),
                    return_when=asyncio.FIRST_COMPLETED,
                )
                if stop in done:
                    return
                if task in done:
                    break
                await self.heartbeat()
                if not await self.db(
                    self.store.fenced,
                    "renew",
                    job,
                    progress=json.dumps({"stage": "executing"}),
                ):
                    return
            if failure is None:
                try:
                    output = task.result()
                    data = json.loads(output)
                    if data.get("kind") == "completed":
                        if business:
                            if pdf:
                                from src.contracts.business_v4 import (
                                    validate_business_identity as validate_pdf,
                                )

                                result = validate_pdf(data["result"], request)
                            elif assisted:
                                from src.contracts.business_v3 import (
                                    validate_business_identity as validate_assisted,
                                )

                                result = validate_assisted(data["result"], request)
                            else:
                                response = BusinessChildSuccessV2.model_validate_json(
                                    output
                                )
                                result = validate_business_identity(
                                    response.result, request
                                )
                            if not await self.verify_business(
                                request, result, job, started, stop
                            ):
                                return
                        else:
                            response = ChildSuccess.model_validate_json(output)
                            result = validate_result(response.result, request.input)
                        if time.monotonic() - started >= self.deadline_seconds:
                            failure = "deadline_exhausted"
                        else:
                            obs = Observations(
                                complete=True,
                                attempts=() if business else result.execution.attempts,
                            )
                            if await self.db(
                                self.store.fenced,
                                "observe",
                                job,
                                observations=obs.model_dump_json(),
                            ):
                                await self.db(
                                    self.store.fenced,
                                    "finish",
                                    job,
                                    result=result.model_dump_json(),
                                )
                            return
                    else:
                        response = ChildFailure.model_validate_json(output)
                        if await self.db(
                            self.store.fenced,
                            "observe",
                            job,
                            observations=response.observations.model_dump_json(),
                        ):
                            await self.db(
                                self.store.fenced,
                                "fail",
                                job,
                                error=response.code,
                                retryable=response.retryable,
                            )
                        return
                except (ValueError, KeyError, TypeError):
                    failure = "invalid_child_output"
            if failure:
                await self.db(
                    self.store.fenced, "fail", job, error=failure, retryable=False
                )
        finally:
            stop.cancel()
            if pdf:
                task.cancel()
            if child.returncode is None:
                await signal_group(signal.SIGTERM)
                try:
                    await asyncio.wait_for(child.wait(), 2)
                except TimeoutError:
                    await signal_group(signal.SIGKILL)
                    await child.wait()
            # Descendants must not outlive the owned execution even if leader exited.
            try:
                await signal_group(signal.SIGKILL)
            except ProcessLookupError:
                pass
            task.cancel()
            await asyncio.gather(task, stop, return_exceptions=True)

    async def run(self):
        while not self.stopping.is_set():
            try:
                await self.heartbeat()
                if self.csv_enabled and self.csv_turn:
                    from src.csv_worker import CsvReconciliationWorker, CsvTaskWorker
                    from src.large_csv_store import CsvStore

                    csv_queue = CsvStore(self.store)
                    csv_job = await self.db(csv_queue.claim)
                    if csv_job is not None:
                        self.csv_turn = False
                        await CsvTaskWorker(
                            csv_queue,
                            api_key=self.matching_api_key,
                            allowed_models=self.matching_allowed_models,
                            client=self.matching_client,
                            stopping=self.stopping,
                            heartbeat=self.heartbeat,
                        ).execute(csv_job)
                        continue
                    final_job = await self.db(csv_queue.claim_reconciliation)
                    if final_job is not None:
                        self.csv_turn = False
                        await CsvReconciliationWorker(
                            csv_queue, stopping=self.stopping, heartbeat=self.heartbeat
                        ).execute(final_job)
                        continue
                job = (
                    await self.db(
                        self.store.extraction_claim_job, matching=self.matching_enabled
                    )
                    if self.extraction_enabled
                    else await self.db(
                        self.store.matching_claim_job
                        if self.matching_enabled
                        else self.store.business_claim
                        if self.business_enabled
                        else self.store.claim
                    )
                )
                if job is not None and not self.stopping.is_set():
                    await self.execute(job)
                self.csv_turn = True
            except Exception:
                # Unknown ownership after DB error: execute's finally reaps child.
                print("workflow_worker_cycle_unavailable", file=sys.stderr, flush=True)
            try:
                await asyncio.wait_for(self.stopping.wait(), 1)
            except TimeoutError:
                pass

    async def heartbeat(self):
        if self.csv_enabled:
            if sys.platform != "linux" or not self.business_enabled:
                raise ValueError("csv_executor_unavailable")
            from src.large_csv_store import CsvStore

            await self.db(CsvStore(self.store).heartbeat, self.id)
        if self.extraction_enabled:
            await self.db(
                self.store.extraction_heartbeat, self.id, matching=self.matching_enabled
            )
            return
        await self.db(
            self.store.matching_heartbeat
            if self.matching_enabled
            else self.store.business_heartbeat
            if self.business_enabled
            else self.store.heartbeat,
            self.id,
        )


def main():
    store = None
    try:
        settings = Settings()
        if not settings.durable_enabled:
            raise ValueError
        store = DurableStore(database_file(settings.database_file))
        key = None
        if settings.matching_enabled and settings.matching_key_file:
            from pathlib import Path

            key = Path(settings.matching_key_file).read_text().strip()
        extraction_key = None
        if settings.extraction_enabled:
            from pathlib import Path

            from src.workflows.extraction_provider import MODEL_PROFILES

            if (
                sys.platform != "linux"
                or not settings.business_enabled
                or not settings.extraction_key_file
                or not settings.extraction_allowed_models
                or not set(settings.extraction_allowed_models) <= MODEL_PROFILES.keys()
            ):
                raise ValueError("extraction_configuration_unavailable")
            extraction_key = Path(settings.extraction_key_file).read_text().strip()
            if not extraction_key:
                raise ValueError("extraction_configuration_unavailable")
        worker = Worker(
            store,
            business_enabled=settings.business_enabled,
            csv_enabled=settings.csv_enabled,
            matching_enabled=settings.matching_enabled,
            matching_api_key=key,
            matching_allowed_models=settings.matching_allowed_models,
            extraction_enabled=settings.extraction_enabled,
            extraction_api_key=extraction_key,
            extraction_allowed_models=settings.extraction_allowed_models,
        )

        async def run():
            loop = asyncio.get_running_loop()
            for sig in (signal.SIGTERM, signal.SIGINT):
                loop.add_signal_handler(sig, worker.stopping.set)
            await worker.run()

        asyncio.run(run())
    except Exception:
        print("workflow_worker_configuration_failed", file=sys.stderr)
        return 1
    finally:
        if store:
            store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
