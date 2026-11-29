"""Application-owned CSV dispatch and readback; no business outcome writes here."""

import hashlib
import json
import time
from collections import OrderedDict
from datetime import datetime
from uuid import UUID, uuid5

import httpx

from src.contracts.business_transport import MAX_OUTPUT, canonical, fingerprint
from src.contracts.large_csv import (
    BatchSnapshot,
    CsvBatchAcceptance,
    CsvBatchSummary,
    CsvCaseEnvelope,
    CsvOutcomeStatus,
)
from src.correction_models import unique_object
from src.csv_projection import project
from src.intake_storage import admitted_reader
from src.sync_mapping import MappingFailure


def hydrate(source, root):
    if "envelope" in source:
        parent = BatchSnapshot.model_validate_json(canonical(source["parent"]))
        return CsvCaseEnvelope.model_validate_json(canonical(source["envelope"])).bind(
            parent
        )
    documents = source["documents"]
    if len(documents) != 4 or sum(d["byte_count"] for d in documents) > 10_000_000:
        raise MappingFailure("workflow_capacity_exceeded")
    deadline = time.monotonic() + 30
    for doc in documents:
        if doc["profile"] != "csv":
            raise MappingFailure("unsupported_workflow_mapping")
        with admitted_reader(
            root, doc.pop("storage_key"), doc["byte_count"], doc["content_hash"]
        ) as stream:
            raw = stream.read(doc.pop("byte_count") + 1)
        if time.monotonic() >= deadline:
            raise MappingFailure("evidence_read_timeout")
        if hashlib.sha256(raw).hexdigest() != doc["content_hash"]:
            raise MappingFailure("evidence_integrity_failed")
        doc["content"] = raw.decode("utf-8")
    req = source["request"]
    parent = BatchSnapshot.model_validate_json(
        canonical(
            dict(
                snapshot_id=req["snapshot_id"],
                organization_id=req["organization_id"],
                batch_id=req["batch_id"],
                context_generation=req["context_generation"],
                configuration=req["configuration"],
                requests=source["requests"],
                context=source["context"],
                documents=documents,
                corrections=source["corrections"],
                line_sources=source["line_sources"],
            )
        )
    )
    return CsvCaseEnvelope(
        parent_fingerprint=fingerprint(parent), request_id=UUID(req["request_id"])
    ).bind(parent)


async def read(client, method, url, payload=None):
    async with client.stream(
        method,
        url,
        content=canonical(payload).encode() if payload is not None else None,
    ) as response:
        if response.headers.get("content-encoding", "identity").lower() != "identity":
            raise MappingFailure("invalid_workflow_response")
        length = response.headers.get("content-length")
        if length is not None and (not length.isdigit() or int(length) > MAX_OUTPUT):
            raise MappingFailure("invalid_workflow_response")
        body = bytearray()
        async for chunk in response.aiter_bytes():
            body.extend(chunk)
            if len(body) > MAX_OUTPUT:
                raise MappingFailure("invalid_workflow_response")
        code = response.status_code
    if code in {408, 429, 500, 502, 503, 504}:
        raise httpx.TransportError("csv_workflow_unavailable")
    if code not in {200, 202, 404}:
        raise MappingFailure(
            "workflow_payload_conflict" if code == 409 else "workflow_contract_rejected"
        )
    return code, json.loads(body, object_pairs_hook=unique_object)


class CsvExchange:
    def __init__(self, worker):
        self.worker = worker
        self.accepted = OrderedDict()
        self.outcomes = OrderedDict()
        self.progress = OrderedDict()

    async def execute(self, job, envelope):
        w, parent = self.worker, envelope.parent
        if not await w.db(w.store.call, "sync_authorized", request=job["request_id"]):
            raise MappingFailure("evidence_unavailable")
        submitting = job["action"] == "submit"
        if w.clock() >= datetime.fromisoformat(job["deadline"]):
            raise MappingFailure("observation_budget_exhausted")
        if submitting and job["attempts"] >= 5:
            raise MappingFailure("submission_budget_exhausted")
        digest = envelope.parent_fingerprint
        identity = uuid5(parent.snapshot_id, "large-csv:" + digest)
        url = f"/internal/v1/csv-batches/{parent.organization_id}/{identity}"
        try:
            if submitting:
                if not await w.db(w.store.owned, "sync_dispatch", job):
                    return
                if digest not in self.accepted:
                    _, value = await read(
                        w.client, "POST", "/internal/v1/csv-batches", parent
                    )
                    accepted = CsvBatchAcceptance.model_validate_json(canonical(value))
                    if (
                        accepted.id != identity
                        or accepted.snapshot_fingerprint != digest
                    ):
                        raise MappingFailure("workflow_identity_mismatch")
                    self.accepted[digest] = identity
                    while len(self.accepted) > 2:
                        self.accepted.popitem(last=False)
                self.accepted.move_to_end(digest)
            if not await w.db(
                w.store.owned, "sync_observe", job, workflow_job=identity
            ):
                return
            code, value = await read(w.client, "GET", url)
            if code == 404:
                self.accepted.pop(digest, None)
                await w.transition(job, "pending", "submit", "workflow_run_not_found")
                return
            summary = CsvBatchSummary.model_validate_json(canonical(value))
            cases = [c for task in summary.tasks for c in task.case_ids]
            if (
                summary.id != identity
                or summary.snapshot_fingerprint != digest
                or len(cases) != len(set(cases))
                or set(cases) != {r.case_id for r in parent.requests}
            ):
                raise MappingFailure("workflow_identity_mismatch")
            signature = fingerprint(summary)
            previous = self.progress.get(digest)
            if previous is None or previous[0] != signature:
                self.progress[digest] = (signature, w.clock())
            self.progress.move_to_end(digest)
            while len(self.progress) > 2:
                self.progress.popitem(last=False)
            own = next(
                t for t in summary.tasks if envelope.request.case_id in t.case_ids
            )
            stages = []
            if own.state != "queued":
                for stage in ("extraction", "matching"):
                    stages.append(
                        dict(
                            stage=stage,
                            state=own.state,
                            unit="requests",
                            running=int(own.state == "running"),
                            completed=int(own.state == "completed"),
                            failed=int(own.state == "failed"),
                            total=1,
                        )
                    )
            if summary.reconciliation and summary.reconciliation.state != "queued":
                state = summary.reconciliation.state
                stages.append(
                    dict(
                        stage="reconciliation",
                        state=state,
                        unit="requests",
                        running=int(state == "running"),
                        completed=int(state == "completed"),
                        failed=int(state == "failed"),
                        total=1,
                    )
                )
            if stages:
                from src.contracts.progress import Observation

                progress = Observation.model_validate_json(
                    canonical(
                        dict(
                            request_id=job["request_id"],
                            job_id=str(identity),
                            organization_id=str(parent.organization_id),
                            case_id=str(envelope.request.case_id),
                            envelope_fingerprint=fingerprint(envelope),
                            attempt_generation=job["generation"],
                            sequence=1,
                            last_progress_at=self.progress[digest][1].isoformat(),
                            stages=stages,
                        )
                    )
                )
                await w.db(
                    w.store.owned,
                    "sync_progress",
                    job,
                    payload=progress.model_dump(mode="json"),
                )
            failed = next(
                (t.terminal_error for t in summary.tasks if t.state == "failed"), None
            )
            if failed or (
                summary.reconciliation and summary.reconciliation.state == "failed"
            ):
                await w.transition(
                    job,
                    "failed",
                    "poll",
                    failed or summary.reconciliation.terminal_error,
                )
                return
            if summary.reconciliation and summary.reconciliation.state == "completed":
                if digest not in self.outcomes:
                    code, value = await read(w.client, "GET", url + "/outcome")
                    status = CsvOutcomeStatus.model_validate_json(canonical(value))
                    if code != 200 or status.state != "completed":
                        raise MappingFailure("csv_outcome_unavailable")
                    self.outcomes[digest] = status.result
                    while len(self.outcomes) > 2:
                        self.outcomes.popitem(last=False)
                self.outcomes.move_to_end(digest)
                from src.business_policy import validate

                result = await w.db(project, self.outcomes[digest], envelope)
                await w.db(validate, result, envelope)
                await w.db(
                    w.store.owned,
                    "sync_import",
                    job,
                    payload=result.model_dump(mode="json"),
                )
            else:
                await w.transition(
                    job,
                    "running"
                    if any(t.state != "queued" for t in summary.tasks)
                    else "pending",
                    "poll",
                    delay=2,
                    count=False,
                )
        except httpx.TransportError:
            await w.transition(
                job,
                "failed" if submitting and job["attempts"] >= 4 else "pending",
                job["action"],
                "workflow_unavailable",
                delay=5,
                count=False,
            )
