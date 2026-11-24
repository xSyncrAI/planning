"""Application-owned, recoverable normalization after successful security checks."""

import asyncio
import errno
import json
import logging
import tempfile
import threading
import time

from sqlalchemy import text

from src.database import transaction
from src.intake_storage import admitted_reader, validation_snapshot, verify_bytes
from src.normalization_database import make_normalization_engine
from src.normalization_parser import items, parse
from src.structured_evidence import AdapterFailure

logger = logging.getLogger(__name__)
SIGNATURE = "CAST(:org AS uuid),CAST(:doc AS uuid),:token"


class Normalizer:
    claim_function = "app.claim_normalization"
    renew_function = "app.renew_normalization"
    fail_function = "app.fail_normalization"

    def __init__(self, runtime, settings):
        self.runtime, self.settings = runtime, settings
        self.stopping = asyncio.Event()
        self.tasks = []
        self.status = "starting"
        self.publication_engine = None
        self.service_engine = None
        self.engine_lock = threading.Lock()

    def call(self, sql, **params):
        store = self.runtime.get_store()
        with self.engine_lock:
            if self.service_engine is None:
                self.service_engine = make_normalization_engine(store.settings)
        with transaction(self.service_engine, store.settings) as c:
            return c.scalar(text(sql), params)

    def dependencies(self):
        try:
            self.call(
                "SELECT to_regprocedure('app.claim_normalization()') IS NOT NULL"
            ) or self.unavailable()
            with tempfile.TemporaryFile() as sample:
                sample.write(
                    b"supplier_id,supplier_name,email_domain,remit_to_address\nS,Sample,,\n"
                )
                sample.seek(0)
                with parse(sample, "csv"):
                    pass
            return "ready"
        except Exception:
            return "dependency_unavailable"

    @staticmethod
    def unavailable():
        raise ValueError("Normalization schema unavailable")

    def publish(self, params, spool):
        store = self.runtime.get_store()
        # Publication holds a distinct connection; claim heartbeats never wait
        # for the normalizer's own single-connection publication transaction.
        with self.engine_lock:
            if self.publication_engine is None:
                self.publication_engine = make_normalization_engine(store.settings)
        with transaction(self.publication_engine, store.settings) as c:
            driver = c.connection.driver_connection
            driver.deadline = time.monotonic() + 60
            driver.io_timeout = 60
            c.exec_driver_sql("SET LOCAL statement_timeout='60s'")
            c.exec_driver_sql("SET LOCAL transaction_timeout='60s'")
            c.exec_driver_sql(
                "CREATE TEMP TABLE normalization_output(ordinal integer,payload jsonb) "
                "ON COMMIT DROP"
            )
            c.exec_driver_sql("GRANT SELECT ON pg_temp.normalization_output TO xs_gate")
            with c.connection.driver_connection.cursor() as cursor:
                with cursor.copy(
                    "COPY pg_temp.normalization_output(ordinal,payload) FROM STDIN"
                ) as copy:
                    for i, item in enumerate(items(spool)):
                        if time.monotonic() >= driver.deadline:
                            driver.close()
                            raise TimeoutError("Normalization publication deadline")
                        copy.write_row((i, json.dumps(item, ensure_ascii=True)))
            return c.scalar(
                text("SELECT app.publish_normalization(" + SIGNATURE + ")"), params
            )

    def work(self, params):
        descriptor = self.call(
            "SELECT app.normalization_descriptor(" + SIGNATURE + ")", **params
        )
        if descriptor is None:
            return None
        try:
            with admitted_reader(
                self.settings.intake_quarantine_root,
                descriptor["storage_key"],
                descriptor["byte_count"],
                descriptor["content_hash"],
            ) as stream:
                with validation_snapshot(
                    stream, descriptor["byte_count"], descriptor["content_hash"]
                ) as sealed:
                    with parse(sealed, descriptor["profile"]) as spool:
                        verify_bytes(
                            stream, descriptor["byte_count"], descriptor["content_hash"]
                        )
                        if not self.stopping.is_set():
                            self.publish(params, spool)
            return None
        except AdapterFailure as exc:
            return exc.reason
        except (FileNotFoundError, ValueError):
            return "storage_integrity"
        except OSError as exc:
            if exc.errno in {errno.ELOOP, errno.ENOTDIR, errno.EINVAL}:
                return "storage_integrity"
            return "dependency_unavailable"

    async def start(self):
        self.tasks = [asyncio.create_task(self.slot()) for _ in range(2)]
        from src.pdf_preparer import PdfPreparer

        self.pdf_preparer = PdfPreparer(self.runtime, self.settings)
        await self.pdf_preparer.start()

    async def close(self):
        self.stopping.set()
        if getattr(self, "pdf_preparer", None) is not None:
            await self.pdf_preparer.close()
        await asyncio.gather(*self.tasks)
        if self.publication_engine is not None:
            self.publication_engine.dispose()
        if self.service_engine is not None:
            self.service_engine.dispose()

    async def pause(self):
        try:
            await asyncio.wait_for(self.stopping.wait(), timeout=2)
        except TimeoutError:
            pass

    async def slot(self):
        probe_due = 0
        loop = asyncio.get_running_loop()
        while not self.stopping.is_set():
            params = None
            try:
                if loop.time() >= probe_due:
                    self.status = await asyncio.to_thread(self.dependencies)
                    probe_due = loop.time() + 30
                if self.status != "ready":
                    await self.pause()
                    continue
                claim = await asyncio.to_thread(
                    self.call, "SELECT " + self.claim_function + "()"
                )
                if claim is None:
                    await self.pause()
                    continue
                params = dict(
                    org=claim["organization_id"],
                    doc=claim["document_id"],
                    token=claim["claim_token"],
                )
                task = asyncio.create_task(asyncio.to_thread(self.work, params))
                try:
                    while not task.done():
                        done, _ = await asyncio.wait({task}, timeout=20)
                        if not done:
                            await asyncio.to_thread(
                                self.call,
                                "SELECT " + self.renew_function + "(" + SIGNATURE + ")",
                                **params,
                            )
                finally:
                    # Never abandon a reader, spool or subprocess on DB failure.
                    reason = await task
                if reason is not None and not self.stopping.is_set():
                    await asyncio.to_thread(
                        self.call,
                        "SELECT " + self.fail_function + "(" + SIGNATURE + ",:reason)",
                        **params,
                        reason=reason,
                    )
                self.status = (
                    "dependency_unavailable"
                    if reason == "dependency_unavailable"
                    else "ready"
                )
            except Exception:
                self.status = "dependency_unavailable"
                if params is not None:
                    try:
                        await asyncio.to_thread(
                            self.call,
                            "SELECT "
                            + self.fail_function
                            + "("
                            + SIGNATURE
                            + ",:reason)",
                            **params,
                            reason="dependency_unavailable",
                        )
                    except Exception:
                        pass  # Persisted lease expiry remains the recovery authority.
                logger.warning("Evidence normalizer dependency unavailable")
                await self.pause()
