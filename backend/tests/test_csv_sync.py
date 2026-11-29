import asyncio
import json
import subprocess
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid5

import httpx
import pytest

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.large_csv import BatchOutcome, BatchSnapshot, CsvCaseEnvelope
from src.csv_sync import CsvExchange


@pytest.mark.parametrize("failed", [False, True])
def test_shared_dispatch_progress_and_outcome_readback_are_correlated(failed):
    workflow = Path(__file__).resolve().parents[2] / "agentic-workflow"
    raw = subprocess.check_output(
        [
            str(workflow / ".venv/bin/python"),
            "-m",
            "tests.large_csv.export_consumer_fixture",
        ],
        cwd=workflow,
        text=True,
    )
    fixture = json.loads(raw)
    parent = BatchSnapshot.model_validate_json(canonical(fixture["parent"]))
    outcome = BatchOutcome.model_validate_json(canonical(fixture["outcome"]))
    digest = fingerprint(parent)
    identity = uuid5(parent.snapshot_id, "large-csv:" + digest)
    seen, imported, progress, transitions = [], [], [], []
    tasks = [
        dict(
            id=str(uuid5(identity, str(i))),
            state="completed",
            case_ids=[str(r.case_id) for r in parent.requests[i : i + 3]],
            attempt_count=1,
            terminal_error=None,
        )
        for i in range(0, len(parent.requests), 3)
    ]
    if failed:
        tasks[-1].update(state="failed", terminal_error="csv_matching_failed")

    def peer(request):
        seen.append((request.method, request.url.path))
        if request.method == "POST":
            assert json.loads(request.content) == fixture["parent"]
            return httpx.Response(
                202, json=dict(id=str(identity), snapshot_fingerprint=digest)
            )
        if request.url.path.endswith("/outcome"):
            assert not failed, "An incomplete registry must never produce an outcome"
            return httpx.Response(
                200,
                json=dict(
                    state="completed",
                    result=fixture["outcome"],
                    attempt_count=1,
                    terminal_error=None,
                ),
            )
        return httpx.Response(
            200,
            json=dict(
                id=str(identity),
                snapshot_fingerprint=digest,
                tasks=tasks,
                reconciliation=None
                if failed
                else dict(state="completed", attempt_count=1, terminal_error=None),
            ),
        )

    def call(*args, **kwargs):
        return True

    def owned(function, job, **kwargs):
        if function == "sync_import":
            imported.append(kwargs["payload"])
        if function == "sync_progress":
            progress.append(kwargs["payload"])
        return True

    async def db(function, *args, **kwargs):
        return function(*args, **kwargs)

    async def transition(*args, **kwargs):
        assert failed
        transitions.append(args)

    async def run():
        async with httpx.AsyncClient(
            base_url="http://workflow", transport=httpx.MockTransport(peer)
        ) as client:
            w = SimpleNamespace(
                client=client,
                db=db,
                clock=lambda: datetime.now(timezone.utc),
                store=SimpleNamespace(call=call, owned=owned),
                transition=transition,
            )
            exchange = CsvExchange(w)
            for req in parent.requests:
                envelope = CsvCaseEnvelope(
                    parent_fingerprint=digest, request_id=req.request_id
                ).bind(parent)
                job = dict(
                    request_id=str(req.request_id),
                    generation=1,
                    action="submit",
                    attempts=0,
                    deadline=(w.clock() + timedelta(minutes=30)).isoformat(),
                )
                await exchange.execute(job, envelope)

    asyncio.run(run())
    assert len([method for method, _ in seen if method == "POST"]) == 1
    if failed:
        assert not imported
        assert not any(path.endswith("/outcome") for _, path in seen)
        assert len(transitions) == len(parent.requests)
        assert all(
            t[1:] == ("failed", "poll", "csv_matching_failed") for t in transitions
        )
        assert {p["stages"][-1]["state"] for p in progress} == {"completed", "failed"}
        return
    assert len(imported) == len(parent.requests)
    assert len([path for method, path in seen if path.endswith("/outcome")]) == 1
    assert len(progress) == len(parent.requests)
    assert all(p["stages"][-1]["state"] == "completed" for p in progress)
    assert {r["case_id"] for r in imported} == {str(r.case_id) for r in parent.requests}
    assert all(
        r["parent_fingerprint"] == digest
        and r["provider_attempts"] == outcome.provider_attempts
        for r in imported
    )
