"Automatic durable security validation, independent of upload/session lifetime."

import asyncio
import io
import logging
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import text

from src.database import transaction
from src.evidence_parser import parse
from src.evidence_scanner import ScanFailure, scan
from src.intake_storage import admitted_reader, validation_snapshot, verify_bytes

logger = logging.getLogger(__name__)
POLICY = "evidence-v1"


@contextmanager
def validated_reader(connection, principal, root, document_id):
    """Owner-authorized reader; unattended work uses live-claim descriptors."""
    record = (
        connection.execute(
            text(
                "SELECT d.storage_key,d.byte_count,d.content_hash,"
                "v.validated_hash,v.policy_version FROM app.documents d "
                "JOIN app.document_validations v ON v.document_id=d.id "
                "AND v.organization_id=d.organization_id "
                "WHERE d.organization_id=:org AND d.id=:id "
                "AND d.state IN ('validated','finalized') "
                "AND v.state='succeeded'"
            ),
            dict(org=principal.organization_id, id=document_id),
        )
        .mappings()
        .first()
    )
    if (
        record is None
        or record["policy_version"] != POLICY
        or record["content_hash"] != record["validated_hash"]
    ):
        raise ValueError("Evidence has no current validation attestation")
    with admitted_reader(
        root, record["storage_key"], record["byte_count"], record["validated_hash"]
    ) as stream:
        yield stream


def validate_document(work, settings):
    "All untrusted interpretation follows a successful scan of these same bytes."
    deadline = time.monotonic() + 60
    profile = Path(work["filename"]).suffix.lower().lstrip(".")
    if (
        not 1 <= work["file_count"] <= 10
        or not 0 <= work["aggregate_bytes"] <= 50_000_000
    ):
        return "storage_integrity", None
    try:
        with admitted_reader(
            settings.intake_quarantine_root,
            work["storage_key"],
            work["byte_count"],
            work["content_hash"],
        ) as stream:
            with validation_snapshot(
                stream, work["byte_count"], work["content_hash"]
            ) as snapshot:
                work["scanner_version"] = scan(
                    snapshot,
                    settings.validation_scanner_host,
                    settings.validation_scanner_port,
                    deadline,
                    True,
                )
                verify_bytes(snapshot, work["byte_count"], work["content_hash"])
                if time.monotonic() >= deadline:
                    return "validation_resource_limit", None
                reason = parse(
                    snapshot, profile, timeout=min(30, deadline - time.monotonic())
                )
                if time.monotonic() >= deadline:
                    return "validation_resource_limit", None
                verify_bytes(snapshot, work["byte_count"], work["content_hash"])
            verify_bytes(stream, work["byte_count"], work["content_hash"])
            return reason, profile if reason is None else None
    except ScanFailure as exc:
        return exc.reason, None
    except (OSError, ValueError):
        return "storage_integrity", None


class Validator:
    def __init__(self, runtime, settings):
        self.runtime, self.settings = runtime, settings
        self.stopping = asyncio.Event()
        self.tasks = []
        self.status = "starting"
        self.probe_due = 0

    def call(self, sql, **parameters):
        store = self.runtime.get_store()
        with transaction(store.engine, store.settings) as connection:
            return connection.scalar(text(sql), parameters)

    def dependencies(self):
        try:
            scan(
                io.BytesIO(b"Synthetic validator readiness"),
                self.settings.validation_scanner_host,
                self.settings.validation_scanner_port,
                time.monotonic() + 10,
            )
            with tempfile.TemporaryFile() as stream:
                stream.write(b"Synthetic validator readiness")
                stream.seek(0)
                if parse(stream, "txt", timeout=10) is not None:
                    return "dependency_unavailable"
            return "ready"
        except ScanFailure:
            return "scanner_unavailable"
        except (OSError, ValueError):
            return "dependency_unavailable"

    async def start(self):
        self.tasks = [asyncio.create_task(self.slot()) for _ in range(2)]

    async def close(self):
        self.stopping.set()
        # Work has an absolute 60-second deadline; keep root reader ownership
        # until all external work and parser children are reaped.
        await asyncio.gather(*self.tasks)

    async def pause(self):
        try:
            await asyncio.wait_for(self.stopping.wait(), timeout=2)
        except TimeoutError:
            pass

    async def slot(self):
        while not self.stopping.is_set():
            try:
                if time.monotonic() >= self.probe_due:
                    self.probe_due = time.monotonic() + 30
                    self.status = await asyncio.to_thread(self.dependencies)
                if self.status != "ready":
                    await self.pause()
                    continue
                work = await asyncio.to_thread(
                    self.call, "SELECT app.claim_validation()"
                )
                if work is None:
                    await self.pause()
                    continue
                valid_claim = True
                task = asyncio.create_task(
                    asyncio.to_thread(validate_document, work, self.settings)
                )
                params = dict(
                    org=work["organization_id"],
                    doc=work["document_id"],
                    token=work["claim_token"],
                )
                try:
                    while not task.done():
                        done, _ = await asyncio.wait({task}, timeout=20)
                        if not done:
                            valid_claim = (
                                bool(
                                    await asyncio.to_thread(
                                        self.call,
                                        (
                                            "SELECT app.renew_validation("
                                            "CAST(:org AS uuid),"
                                            "CAST(:doc AS uuid),:token)"
                                        ),
                                        **params,
                                    )
                                )
                                and valid_claim
                            )
                finally:
                    # A DB failure must not abandon a thread holding private files.
                    reason, profile = await task
                if valid_claim and not self.stopping.is_set():
                    await asyncio.to_thread(
                        self.call,
                        (
                            "SELECT app.finish_validation("
                            "CAST(:org AS uuid),CAST(:doc AS uuid),"
                            ":token,:reason,:profile,:hash,:scanner)"
                        ),
                        **params,
                        reason=reason,
                        profile=profile,
                        hash=work["content_hash"] if reason is None else None,
                        scanner=work.get("scanner_version"),
                    )
                self.status = (
                    "scanner_unavailable"
                    if reason in ("scanner_unavailable", "scanner_error")
                    else "ready"
                )
            except Exception:
                self.status = "dependency_unavailable"
                # Never log driver exceptions, work descriptors or uploaded values.
                logger.warning("Evidence validator dependency unavailable")
                await self.pause()
