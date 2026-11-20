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
    ):
        self.store = store
        self.business_enabled = business_enabled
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
        verification = asyncio.create_task(
            BusinessPipeline().run(request, budget=budget)
        )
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
        business = (
            job["input_payload"].get("transport_version") == "durable-business-v2"
        )
        input_limit = BUSINESS_MAX_INPUT if business else MAX_INPUT
        output_limit = BUSINESS_MAX_OUTPUT if business else MAX_OUTPUT
        try:
            if business and not self.business_enabled:
                raise ValueError("business_executor_disabled")
            request = (
                BusinessSubmissionV2 if business else RunSubmission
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
        child = await asyncio.create_subprocess_exec(
            *self.command,
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=env,
            start_new_session=True,
        )

        async def bounded(stream, limit):
            data = bytearray()
            while chunk := await stream.read(65536):
                data.extend(chunk)
                if len(data) > limit:
                    raise ValueError("child_output_limit")
            return bytes(data)

        async def exchange():
            child.stdin.write(raw)
            await child.stdin.drain()
            child.stdin.close()
            stdout, stderr = await asyncio.gather(
                bounded(child.stdout, output_limit + 1024), bounded(child.stderr, 16384)
            )
            await child.wait()
            if stderr or child.returncode:
                raise ValueError("child_execution_failed")
            return stdout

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
            if child.returncode is None:
                os.killpg(child.pid, signal.SIGTERM)
                try:
                    await asyncio.wait_for(child.wait(), 2)
                except TimeoutError:
                    os.killpg(child.pid, signal.SIGKILL)
                    await child.wait()
            # Descendants must not outlive the owned execution even if leader exited.
            try:
                os.killpg(child.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            task.cancel()
            await asyncio.gather(task, stop, return_exceptions=True)

    async def run(self):
        while not self.stopping.is_set():
            try:
                await self.heartbeat()
                job = await self.db(
                    self.store.business_claim
                    if self.business_enabled
                    else self.store.claim
                )
                if job is not None and not self.stopping.is_set():
                    await self.execute(job)
            except Exception:
                # Unknown ownership after DB error: execute's finally reaps child.
                print("workflow_worker_cycle_unavailable", file=sys.stderr, flush=True)
            try:
                await asyncio.wait_for(self.stopping.wait(), 1)
            except TimeoutError:
                pass

    async def heartbeat(self):
        await self.db(
            self.store.business_heartbeat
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
        worker = Worker(store, business_enabled=settings.business_enabled)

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
