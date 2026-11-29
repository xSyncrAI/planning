"""Application-owned dispatch supervisor; no business outcomes or payment writes."""

import asyncio
import json
import signal
import sys
from datetime import datetime, timezone
from uuid import uuid4

import httpx

from src.config import Settings
from src.contracts.business_transport import MAX_OUTPUT, Status, canonical, fingerprint
from src.correction_models import unique_object
from src.sync_mapping import MappingFailure, hydrate, validate_result
from src.sync_store import SyncStore, secret

BACKOFF = (5, 15, 30, 60, 60)


class SyncWorker:
    def __init__(
        self,
        store,
        client,
        root,
        *,
        clock=None,
        heartbeat_seconds=20,
        extraction_enabled=False,
        large_csv_enabled=False,
    ):
        self.store, self.client, self.root = store, client, root
        self.extraction_enabled = extraction_enabled
        self.large_csv_enabled = large_csv_enabled
        from src.csv_sync import CsvExchange

        self.csv_exchange = CsvExchange(self)
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.stopping = asyncio.Event()
        self.worker_id = uuid4()
        self.heartbeat_seconds = heartbeat_seconds

    async def db(self, function, *args, **kwargs):
        return await asyncio.to_thread(function, *args, **kwargs)

    async def transition(self, job, state, action, error=None, delay=5, count=False):
        return await self.db(
            self.store.owned,
            "sync_transition",
            job,
            state=state,
            action=action,
            error=error,
            delay=delay,
            count=count,
        )

    async def exchange(self, job, envelope):
        if not await self.db(
            self.store.call, "sync_authorized", request=job["request_id"]
        ):
            raise MappingFailure("evidence_unavailable")
        submitting = job["action"] == "submit"
        if self.clock() >= datetime.fromisoformat(job["deadline"]) or (
            submitting and job["attempts"] >= 5
        ):
            raise MappingFailure(
                "observation_budget_exhausted"
                if job["attempts"] < 5
                else "submission_budget_exhausted"
            )
        if submitting and not await self.db(self.store.owned, "sync_dispatch", job):
            return
        method = "POST" if submitting else "GET"
        url = "/internal/v1/business-runs" + (
            "" if submitting else "/" + job["request_id"]
        )
        try:
            async with self.client.stream(
                method,
                url,
                content=canonical(envelope).encode() if submitting else None,
            ) as response:
                if (
                    response.headers.get("content-encoding", "identity").lower()
                    != "identity"
                ):
                    raise MappingFailure("invalid_workflow_response")
                length = response.headers.get("content-length")
                if length is not None and (
                    not length.isdigit() or int(length) > MAX_OUTPUT
                ):
                    raise MappingFailure("invalid_workflow_response")
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > MAX_OUTPUT:
                        raise MappingFailure("invalid_workflow_response")
                code = response.status_code
            if code in (200, 202):
                parsed = json.loads(bytes(body), object_pairs_hook=unique_object)
                from src.contracts.business_v2 import BusinessStatusV2
                from src.contracts.business_v3 import BusinessStatusV3
                from src.contracts.business_v4 import BusinessStatusV4

                model = (
                    BusinessStatusV4
                    if envelope.transport_version == "durable-business-v4"
                    else BusinessStatusV3
                    if envelope.transport_version == "durable-business-v3"
                    else BusinessStatusV2
                    if envelope.transport_version == "durable-business-v2"
                    else Status
                )
                status = model.model_validate_json(canonical(parsed))
                req = envelope.request
                if (
                    str(status.request_id) != job["request_id"]
                    or status.organization_id != req.organization_id
                    or status.case_id != req.case_id
                    or status.envelope_fingerprint != fingerprint(envelope)
                ):
                    raise MappingFailure("workflow_identity_mismatch")
                if not await self.db(
                    self.store.owned, "sync_observe", job, workflow_job=status.job_id
                ):
                    return
                await self.observe_progress(job, status, envelope)
                if status.state == "completed":
                    result = validate_result(
                        status.result.model_dump(mode="json"), envelope
                    )
                    await self.db(
                        self.store.owned,
                        "sync_import",
                        job,
                        payload=result.model_dump(mode="json"),
                    )
                elif status.state == "failed":
                    await self.transition(
                        job, "failed", "poll", status.terminal_error, count=False
                    )
                else:
                    await self.transition(
                        job,
                        "running" if status.state == "running" else "pending",
                        "poll",
                        delay=2,
                        count=False,
                    )
                return
            if code == 404 and not submitting:
                await self.transition(
                    job, "pending", "submit", "workflow_run_not_found"
                )
                return
            if code == 503:
                try:
                    failure = json.loads(body).get("error", {}).get("code")
                except (ValueError, AttributeError):
                    failure = None
                if failure in {
                    "business_pipeline_unavailable",
                    "unsupported_transport",
                    "pdf_extraction_unavailable",
                }:
                    raise MappingFailure("business_pipeline_unavailable")
            if code in (408, 429, 500, 502, 503, 504):
                raise httpx.TransportError("transient")
            raise MappingFailure(
                "workflow_payload_conflict"
                if code == 409
                else "workflow_contract_rejected"
            )
        except httpx.TransportError:
            attempt = job["attempts"]
            await self.transition(
                job,
                "failed" if submitting and attempt >= 4 else "pending",
                job["action"],
                "workflow_unavailable",
                BACKOFF[min(attempt, 4)],
                False,
            )

    async def observe_progress(self, job, status, envelope):
        # Optional separate versioned endpoint: legacy workers return 404.
        from src.contracts.progress import Observation

        try:
            async with self.client.stream(
                "GET", "/internal/v1/business-runs/" + job["request_id"] + "/progress"
            ) as response:
                body = bytearray()
                async for chunk in response.aiter_bytes():
                    body.extend(chunk)
                    if len(body) > 16384:
                        raise MappingFailure("invalid_progress_response")
                if response.status_code in {404, 503}:
                    return
                if response.status_code != 200:
                    raise MappingFailure("invalid_progress_response")
            value = Observation.model_validate_json(body)
            req = envelope.request
            if (
                value.request_id != status.request_id
                or value.job_id != status.job_id
                or value.organization_id != req.organization_id
                or value.case_id != req.case_id
                or value.envelope_fingerprint != fingerprint(envelope)
            ):
                raise MappingFailure("progress_identity_mismatch")
            await self.db(
                self.store.owned,
                "sync_progress",
                job,
                payload=value.model_dump(mode="json"),
            )
        except (httpx.TransportError, ValueError):
            # Observation cannot convert a genuine terminal business result to failure.
            return

    async def execute(self, job):
        lost = asyncio.Event()

        async def renewal():
            while not self.stopping.is_set():
                try:
                    await asyncio.wait_for(self.stopping.wait(), self.heartbeat_seconds)
                    return
                except TimeoutError:
                    try:
                        await self.db(
                            self.store.call, "sync_heartbeat", worker=self.worker_id
                        )
                        if not await self.db(self.store.owned, "sync_renew", job):
                            lost.set()
                            return
                    except Exception:
                        lost.set()
                        return

        async def work():
            try:
                source = await self.db(self.store.owned, "sync_sources", job)
                if source is None:
                    return
                csv = (
                    source.get("large_csv")
                    or source.get("envelope", {}).get("transport_version")
                    == "durable-csv-case-v1"
                )
                job["_csv"] = bool(csv)
                if csv:
                    from src.csv_sync import hydrate as hydrate_csv

                    envelope = await asyncio.to_thread(hydrate_csv, source, self.root)
                else:
                    envelope = await asyncio.to_thread(
                        hydrate, source, self.root, integrated=True
                    )
                if not await self.db(
                    self.store.owned,
                    "sync_freeze",
                    job,
                    payload=dict(
                        envelope=envelope.model_dump(mode="json"),
                        parent=envelope.parent.model_dump(mode="json"),
                    )
                    if csv
                    else envelope.model_dump(mode="json"),
                ):
                    return
                try:
                    async with asyncio.timeout(60 if csv else 30):
                        if csv:
                            await self.csv_exchange.execute(job, envelope)
                        else:
                            await self.exchange(job, envelope)
                except TimeoutError:
                    await self.transition(
                        job,
                        "failed"
                        if job["action"] == "submit" and job["attempts"] >= 4
                        else "pending",
                        job["action"],
                        "workflow_timeout",
                        BACKOFF[min(job["attempts"], 4)],
                    )
            except MappingFailure as exc:
                await self.transition(job, "failed", job["action"], exc.code)
            except (ValueError, KeyError, TypeError, UnicodeError):
                await self.transition(
                    job, "failed", job["action"], "invalid_workflow_mapping"
                )

        renewal_task = asyncio.create_task(renewal())
        task = asyncio.create_task(work())
        stop = asyncio.create_task(self.stopping.wait())
        fence = asyncio.create_task(lost.wait())
        try:
            await asyncio.wait((task, stop, fence), return_when=asyncio.FIRST_COMPLETED)
            if task.done():
                await task
        finally:
            for pending in (task, renewal_task, stop, fence):
                pending.cancel()
            await asyncio.gather(
                task, renewal_task, stop, fence, return_exceptions=True
            )

    async def deliveries(self):
        while not self.stopping.is_set():
            try:
                await self.db(self.store.call, "sync_heartbeat", worker=self.worker_id)
                job = await self.db(self.store.claim)
                if job:
                    await self.execute(job)
            except Exception:
                print("application_sync_cycle_unavailable", file=sys.stderr, flush=True)
            try:
                await asyncio.wait_for(self.stopping.wait(), 1)
            except TimeoutError:
                pass

    async def promote(self, job):
        lost = asyncio.Event()

        async def renewal():
            while not self.stopping.is_set():
                try:
                    await asyncio.wait_for(self.stopping.wait(), self.heartbeat_seconds)
                    return
                except TimeoutError:
                    if not await self.db(self.store.owned, "business_renew", job):
                        lost.set()
                        return

        async def work():
            try:
                from src.business_policy import validate
                from src.contracts.business_v2 import BusinessSubmissionV2
                from src.contracts.business_v3 import BusinessSubmissionV3
                from src.contracts.business_v4 import BusinessSubmissionV4

                model = (
                    BusinessSubmissionV4
                    if job["envelope"].get("transport_version") == "durable-business-v4"
                    else BusinessSubmissionV3
                    if job["envelope"].get("transport_version") == "durable-business-v3"
                    else BusinessSubmissionV2
                )
                if job["envelope"].get("transport_version") == "durable-csv-case-v1":
                    from src.contracts.large_csv import BatchSnapshot, CsvCaseEnvelope

                    parent = BatchSnapshot.model_validate_json(canonical(job["parent"]))
                    envelope = CsvCaseEnvelope.model_validate_json(
                        canonical(job["envelope"])
                    ).bind(parent)
                else:
                    envelope = model.model_validate_json(canonical(job["envelope"]))
                await asyncio.to_thread(validate, job["payload"], envelope)
                await self.db(
                    self.store.owned,
                    "business_promote",
                    job,
                    fingerprint=job["fingerprint"],
                )
            except (ValueError, KeyError, TypeError):
                await self.db(
                    self.store.owned,
                    "business_fail",
                    job,
                    error="invalid_business_result",
                )

        tasks = [
            asyncio.create_task(work()),
            asyncio.create_task(renewal()),
            asyncio.create_task(lost.wait()),
            asyncio.create_task(self.stopping.wait()),
        ]
        try:
            await asyncio.wait(
                (tasks[0], tasks[2], tasks[3]), return_when=asyncio.FIRST_COMPLETED
            )
            if tasks[0].done():
                await tasks[0]
        finally:
            for task in tasks:
                task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)

    async def promotions(self):
        while not self.stopping.is_set():
            try:
                job = await self.db(self.store.call, "business_claim")
                if job:
                    await self.promote(job)
            except Exception:
                print(
                    "application_promotion_cycle_unavailable",
                    file=sys.stderr,
                    flush=True,
                )
            try:
                await asyncio.wait_for(self.stopping.wait(), 1)
            except TimeoutError:
                pass

    async def extraction_capability(self):
        if not self.extraction_enabled:
            return
        while not self.stopping.is_set():
            available = False
            try:
                async with asyncio.timeout(5):
                    async with self.client.stream(
                        "GET", "/internal/v1/business-capability"
                    ) as response:
                        data = bytearray()
                        async for chunk in response.aiter_bytes():
                            data.extend(chunk)
                            if len(data) > 8192:
                                raise ValueError("capability_capacity")
                        if response.status_code == 200:
                            from src.contracts.business_v4 import BusinessCapabilityV4

                            capability = BusinessCapabilityV4.model_validate_json(data)
                            available = capability.available
            except (ValueError, httpx.HTTPError, TimeoutError):
                pass
            try:
                await self.db(
                    self.store.call,
                    "pdf_capability_heartbeat",
                    worker=self.worker_id,
                    available=available,
                )
            except Exception:
                print(
                    "application_pdf_capability_unavailable",
                    file=sys.stderr,
                    flush=True,
                )
            try:
                await asyncio.wait_for(self.stopping.wait(), 10)
            except TimeoutError:
                pass

    async def csv_capability(self):
        if not self.large_csv_enabled:
            return
        from src.contracts.large_csv import BatchCapability
        from src.csv_sync import read

        while not self.stopping.is_set():
            available = False
            try:
                async with asyncio.timeout(5):
                    code, value = await read(
                        self.client, "GET", "/internal/v1/csv-capability"
                    )
                    available = (
                        code == 200
                        and BatchCapability.model_validate_json(
                            canonical(value)
                        ).available
                    )
            except (ValueError, httpx.HTTPError, TimeoutError):
                pass
            try:
                await self.db(
                    self.store.call,
                    "csv_capability_heartbeat",
                    worker=self.worker_id,
                    available=available,
                )
            except Exception:
                print(
                    "application_csv_capability_unavailable",
                    file=sys.stderr,
                    flush=True,
                )
            try:
                await asyncio.wait_for(self.stopping.wait(), 10)
            except TimeoutError:
                pass

    async def run(self):
        await asyncio.gather(
            self.deliveries(),
            self.promotions(),
            self.extraction_capability(),
            self.csv_capability(),
        )


def main():
    store = None
    try:
        settings = Settings()
        if not settings.sync_enabled:
            raise ValueError("Application sync is disabled")
        store = SyncStore(settings.sync_database_file)

        async def run():
            async with httpx.AsyncClient(
                base_url=settings.workflow_base_url,
                headers={
                    "Authorization": "Bearer "
                    + secret(settings.sync_service_secret_file),
                    "Content-Type": "application/json",
                },
                timeout=httpx.Timeout(20, connect=5),
                follow_redirects=False,
                trust_env=False,
            ) as client:
                worker = SyncWorker(
                    store,
                    client,
                    settings.intake_quarantine_root,
                    extraction_enabled=settings.extraction_configuration is not None,
                    large_csv_enabled=settings.large_csv_enabled,
                )
                loop = asyncio.get_running_loop()
                for sig in (signal.SIGINT, signal.SIGTERM):
                    loop.add_signal_handler(sig, worker.stopping.set)
                await worker.run()

        asyncio.run(run())
    except Exception:
        print("application_sync_configuration_failed", file=sys.stderr)
        return 1
    finally:
        if store:
            store.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
