"""039 transport failures preserve immutable request identity and budget state."""

import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import httpx
import pytest

from src.contracts.business_transport import (
    Capability,
    Check,
    Document,
    Status,
    canonical,
    fingerprint,
    runtime_only,
)
from src.sync_mapping import MappingFailure
from src.sync_worker import SyncWorker


def test_closed_wire_and_reserved_runtime_keys():
    with pytest.raises(ValueError):
        Capability.model_validate({"available": False, "labels": {}})
    with pytest.raises(ValueError):
        runtime_only({"nested": [{"ground_truth": "clear"}]})
    assert canonical({"x": "1.00", "y": None}) == '{"x":"1.00","y":null}'
    assert fingerprint({"b": 1, "a": 2}) == fingerprint({"a": 2, "b": 1})


def test_document_hash_and_check_execution():
    with pytest.raises(ValueError, match="source_hash_mismatch"):
        Document.model_validate_json(
            canonical(
                dict(
                    document_id=str(uuid4()),
                    occurrence_id=str(uuid4()),
                    content_hash="0" * 64,
                    normalization_id=str(uuid4()),
                    profile="csv",
                    content="modified",
                    source_records=[],
                    source_rows=[],
                    normalization_references=[],
                )
            )
        )
    with pytest.raises(ValueError, match="check_execution_mismatch"):
        Check.model_validate_json(
            canonical(
                dict(
                    id=str(uuid4()),
                    check_type="quantity",
                    scope="po_line",
                    subject="PO-1",
                    participants=[dict(case_id=str(uuid4()), role="invoice")],
                    execution_state="processing_failed",
                    result="fail",
                    issue_category="processing",
                    compared={},
                    provenance_ids=[],
                )
            )
        )


def test_status_requires_a_result_only_on_completion():
    with pytest.raises(ValueError, match="status_output_mismatch"):
        Status.model_validate_json(
            canonical(
                dict(
                    transport_version="durable-business-v1",
                    request_id=str(uuid4()),
                    job_id=str(uuid4()),
                    organization_id=str(uuid4()),
                    case_id=str(uuid4()),
                    envelope_fingerprint="a" * 64,
                    state="completed",
                )
            )
        )


class Store:
    def __init__(self):
        self.transitions = []

    def call(self, *args, **kwargs):
        return True

    def owned(self, fn, job, **kwargs):
        self.transitions.append((fn, kwargs))
        return True


def job(action="submit", attempts=0):
    return dict(
        request_id=str(uuid4()),
        action=action,
        attempts=attempts,
        deadline=(datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat(),
    )


@pytest.mark.parametrize(
    "code,action,error,count",
    [
        (503, "submit", "workflow_unavailable", False),
        (409, "submit", "workflow_payload_conflict", False),
        (404, "poll", "workflow_run_not_found", False),
    ],
)
def test_http_failure_classification(code, action, error, count):
    store = Store()
    j = job(action)

    # A JSON-compatible envelope is sufficient for transport error paths.
    async def execute():
        async with httpx.AsyncClient(
            base_url="http://peer.test",
            transport=httpx.MockTransport(
                lambda _: httpx.Response(code, json={"error": {"code": "temporary"}})
            ),
        ) as client:
            worker = SyncWorker(store, client, "unused")
            try:
                await worker.exchange(j, {})
            except MappingFailure as exc:
                assert exc.code == error

    asyncio.run(execute())
    if code != 409:
        _, transition = store.transitions[-1]
        assert transition["error"] == error and transition["count"] == count


def test_budget_exhaustion_does_not_create_new_identity():
    async def run():
        async with httpx.AsyncClient(base_url="http://peer.test") as client:
            with pytest.raises(MappingFailure, match="submission_budget_exhausted"):
                await SyncWorker(Store(), client, "unused").exchange(
                    job(attempts=5), {}
                )

    asyncio.run(run())


def test_unavailable_pipeline_is_terminal_and_never_skeleton():
    urls = []

    def peer(request):
        urls.append(request.url.path)
        return httpx.Response(
            503, json={"error": {"code": "business_pipeline_unavailable"}}
        )

    async def run():
        async with httpx.AsyncClient(
            base_url="http://peer.test", transport=httpx.MockTransport(peer)
        ) as client:
            with pytest.raises(MappingFailure, match="business_pipeline_unavailable"):
                await SyncWorker(Store(), client, "unused").exchange(job(), {})

    asyncio.run(run())
    assert urls == ["/internal/v1/business-runs"]


def test_renewal_runs_during_http_and_lost_ownership_cancels_publication(monkeypatch):
    from src import sync_worker

    class Envelope:
        def model_dump(self, **kwargs):
            return {}

    class LeaseStore(Store):
        def __init__(self):
            super().__init__()
            self.renewals = 0

        def owned(self, fn, job, **kwargs):
            self.transitions.append((fn, kwargs))
            if fn == "sync_sources":
                return {}
            if fn == "sync_renew":
                self.renewals += 1
                return self.renewals < 2
            return True

    store = LeaseStore()
    monkeypatch.setattr(sync_worker, "hydrate", lambda *args, **kwargs: Envelope())
    cancelled = []

    async def slow_exchange(self, job, envelope):
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    monkeypatch.setattr(SyncWorker, "exchange", slow_exchange)

    async def run():
        async with httpx.AsyncClient(base_url="http://peer.test") as client:
            worker = SyncWorker(store, client, "unused", heartbeat_seconds=0.01)
            await asyncio.wait_for(worker.execute(job()), 1)

    asyncio.run(run())
    assert store.renewals == 2 and cancelled == [True]
    assert not any(fn == "sync_import" for fn, _ in store.transitions)


def test_stopping_worker_cancels_outstanding_http(monkeypatch):
    from src import sync_worker

    class Envelope:
        def model_dump(self, **kwargs):
            return {}

    class StopStore(Store):
        def owned(self, fn, job, **kwargs):
            return {} if fn == "sync_sources" else True

    monkeypatch.setattr(sync_worker, "hydrate", lambda *args, **kwargs: Envelope())
    started = asyncio.Event()
    cancelled = []

    async def slow(self, job, envelope):
        started.set()
        try:
            await asyncio.sleep(5)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    monkeypatch.setattr(SyncWorker, "exchange", slow)

    async def run():
        async with httpx.AsyncClient(base_url="http://peer.test") as client:
            worker = SyncWorker(StopStore(), client, "unused")
            task = asyncio.create_task(worker.execute(job()))
            await started.wait()
            worker.stopping.set()
            await asyncio.wait_for(task, 1)

    asyncio.run(run())
    assert cancelled == [True]


def test_expired_observation_budget_does_not_submit():
    store = Store()
    j = job()
    j["deadline"] = (datetime.now(timezone.utc) - timedelta(seconds=1)).isoformat()

    async def run():
        async with httpx.AsyncClient(base_url="http://peer.test") as client:
            with pytest.raises(MappingFailure, match="observation_budget_exhausted"):
                await SyncWorker(store, client, "unused").exchange(j, {})

    asyncio.run(run())
    assert not store.transitions


@pytest.mark.parametrize(
    "headers",
    [{"content-length": str(32 * 1024 * 1024 + 1)}, {"content-encoding": "gzip"}],
)
def test_response_bounds_reject_before_reading_untrusted_stream(headers):
    consumed = []

    class Stream(httpx.AsyncByteStream):
        async def __aiter__(self):
            consumed.append(True)
            yield b"{}"

    async def run():
        async with httpx.AsyncClient(
            base_url="http://peer.test",
            transport=httpx.MockTransport(
                lambda _: httpx.Response(503, headers=headers, stream=Stream())
            ),
        ) as client:
            with pytest.raises(MappingFailure, match="invalid_workflow_response"):
                await SyncWorker(Store(), client, "unused").exchange(job(), {})

    asyncio.run(run())
    assert not consumed


def test_successful_observation_polls_workflow_again_after_two_seconds():
    from pathlib import Path

    from src.contracts.business_v2 import BusinessSubmissionV2

    envelope = BusinessSubmissionV2.model_validate_json(
        (
            Path(__file__).resolve().parents[2]
            / "agentic-workflow/tests/integration/application-envelope.json"
        ).read_text()
    )
    store = Store()
    j = job("poll")
    j["request_id"] = str(envelope.request.request_id)
    status = dict(
        transport_version="durable-business-v2",
        request_id=j["request_id"],
        job_id=str(uuid4()),
        organization_id=str(envelope.request.organization_id),
        case_id=str(envelope.request.case_id),
        envelope_fingerprint=fingerprint(envelope),
        state="running",
        result=None,
        terminal_error=None,
    )

    async def run():
        async with httpx.AsyncClient(
            base_url="http://peer.test",
            transport=httpx.MockTransport(
                lambda r: (
                    httpx.Response(404)
                    if r.url.path.endswith("/progress")
                    else httpx.Response(200, json=status)
                )
            ),
        ) as client:
            await SyncWorker(store, client, "unused").exchange(j, envelope)

    asyncio.run(run())
    fn, transition = store.transitions[-1]
    assert fn == "sync_transition" and transition["delay"] == 2
