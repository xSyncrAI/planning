"""Offline transport, supervision and failure classification boundaries."""

import asyncio
import json
import sys
from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.apis import create_app
from src.config import Settings
from src.contracts.durable import RunSubmission
from src.durable_config import database_file, service_secret
from src.durable_worker import Worker


def snapshot():
    sample = json.loads(
        (
            Path(__file__).resolve().parents[1] / "examples/business-request.json"
        ).read_text()
    )
    return dict(transport_version="durable-skeleton-v1", input=sample)


def test_canonical_replay_and_closed_input():
    value = snapshot()
    a = RunSubmission.model_validate_json(json.dumps(value))
    b = RunSubmission.model_validate_json(json.dumps(value, sort_keys=True, indent=3))
    assert a.fingerprint() == b.fingerprint()
    value["input"]["metadata"]["batch_context_version"] = "2"
    assert (
        a.fingerprint()
        != RunSubmission.model_validate_json(json.dumps(value)).fingerprint()
    )
    value["labels"] = True
    with pytest.raises(ValidationError):
        RunSubmission.model_validate_json(json.dumps(value))


def test_private_configuration_redacts_errors(tmp_path):
    p = tmp_path / "private"
    p.write_text("secret-must-not-be-echoed")
    for loader in (database_file, service_secret):
        with pytest.raises(ValueError) as exc:
            loader(p)
        assert "must-not-be-echoed" not in str(exc.value)
    p.write_text(
        json.dumps(
            dict(
                host="localhost",
                port=5432,
                database="synthetic",
                username="runtime",
                password="synthetic-password",
                capability="app",
            )
        )
    )
    with pytest.raises(ValueError):
        database_file(p)


def test_disabled_and_bad_enabled_configuration():
    with TestClient(create_app(Settings(_env_file=None))) as client:
        assert client.post("/internal/v1/runs", json=snapshot()).status_code == 503
        assert client.get("/health/live").status_code == 200
        assert client.get("/health/ready").status_code == 503
    with pytest.raises(ValueError, match="private workflow"):
        create_app(Settings(_env_file=None, durable_enabled=True))


class Store:
    def __init__(self, ownership=True):
        self.calls = []
        self.ownership = ownership

    def fenced(self, method, job, **kw):
        self.calls.append((method, kw))
        return self.ownership

    def heartbeat(self, worker):
        self.calls.append(("heartbeat", {}))

    matching_heartbeat = heartbeat


def job():
    return dict(id=uuid4(), input_payload=snapshot())


@pytest.mark.parametrize(
    "mode", ["deadline", "lost", "shutdown", "oversize", "invalid"]
)
@pytest.mark.parametrize("assisted", [False, True])
def test_supervisor_terminates_blocking_or_invalid_child(mode, assisted):
    selected_job = job()
    if assisted:
        from tests.matching.test_broker import request

        selected_job["input_payload"] = request(False).model_dump(mode="json")

    async def run():
        store = Store(ownership=mode != "lost")
        code = "import time;time.sleep(10)"
        if mode == "oversize":
            code = 'print("x"*5000000)'
        if mode == "invalid":
            code = 'print("{}")'
        w = Worker(
            store,
            command=[sys.executable, "-I", "-c", code],
            heartbeat_seconds=0.05,
            deadline_seconds=0.3,
            business_enabled=assisted,
            matching_enabled=assisted,
        )
        task = asyncio.create_task(w.execute(selected_job))
        if mode == "shutdown":
            await asyncio.sleep(0.1)
            w.stopping.set()
        await asyncio.wait_for(task, 4)
        methods = [c[0] for c in store.calls]
        assert "finish" not in methods
        if mode in {"deadline", "oversize", "invalid"}:
            assert "fail" in methods
        else:
            assert "fail" not in methods
        if mode == "deadline":
            assert any(k.get("error") == "deadline_exhausted" for _, k in store.calls)

    asyncio.run(run())


def test_completed_child_revalidates_lineage_and_preserves_demonstration():
    async def run():
        store = Store()
        await Worker(store).execute(job())
        results = [json.loads(kw["result"]) for op, kw in store.calls if op == "finish"]
        assert len(results) == 1
        assert results[0]["analysis"]["clearance_eligible"] is False
        assert results[0]["metadata"]["model_version"] is None
        observations = [
            json.loads(kw["observations"]) for op, kw in store.calls if op == "observe"
        ]
        assert observations[0]["complete"] and len(observations[0]["attempts"]) == 3

    asyncio.run(run())


@pytest.mark.parametrize(
    "code,retryable",
    [
        ("provider_unavailable", True),
        ("invalid_response", False),
        ("deadline_exhausted", False),
    ],
)
def test_child_failure_classification_and_metadata(code, retryable):
    async def run():
        store = Store()
        output = json.dumps(
            dict(
                kind="failed",
                code=code,
                retryable=retryable,
                observations=dict(complete=True, attempts=[]),
            )
        )
        worker = Worker(
            store, command=[sys.executable, "-I", "-c", "print(" + repr(output) + ")"]
        )
        await worker.execute(job())
        failures = [kw for op, kw in store.calls if op == "fail"]
        assert failures == [dict(error=code, retryable=retryable)]
        assert not any(op == "finish" for op, _ in store.calls)

    asyncio.run(run())


def test_corrupt_child_output_is_never_published():
    from src.workflows.business import BusinessRunner

    request = RunSubmission.model_validate_json(json.dumps(snapshot()))
    result = BusinessRunner()(request.input).model_dump(mode="json")
    result["metadata"]["input_revision"] = "999"
    output = json.dumps(dict(kind="completed", result=result))

    async def run():
        store = Store()
        worker = Worker(
            store, command=[sys.executable, "-I", "-c", "print(" + repr(output) + ")"]
        )
        await worker.execute(job())
        assert not any(op == "finish" for op, _ in store.calls)
        assert any(kw.get("error") == "invalid_child_output" for _, kw in store.calls)

    asyncio.run(run())


def test_contract_export_ignores_enabled_runtime_environment(monkeypatch):
    from src.contracts.export import export

    monkeypatch.setenv("SYNCRAI_WORKFLOW_DURABLE_ENABLED", "true")
    monkeypatch.setenv("SYNCRAI_WORKFLOW_DATABASE_FILE", "/missing-private-runtime")
    assert "/internal/v1/runs" in export()["paths"]


def test_invalid_persisted_snapshot_is_permanent_without_starting_child():
    async def run():
        store = Store()
        worker = Worker(store, command=["/not-a-real-command"])
        await worker.execute(dict(id=uuid4(), input_payload={"unsupported": True}))
        assert store.calls == [
            ("fail", dict(error="invalid_business_request", retryable=False))
        ]

    asyncio.run(run())
