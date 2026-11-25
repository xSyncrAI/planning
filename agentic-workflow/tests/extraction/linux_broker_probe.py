"""Real Linux IPC/TSYNC extraction probe with a zero-call SDK mock supervisor."""

import asyncio
import json
import os
import socket
import sys
from pathlib import Path

from src.contracts.business_transport import canonical
from src.contracts.business_v4 import BusinessSubmissionV4
from src.durable_isolation import isolate
from src.extraction_proxy import ExtractionProxy
from tests.extraction.broker_fixtures import setup


def blocked():
    try:
        open("/run/secrets/workflow_runtime")
        raise AssertionError("secret file readable")
    except PermissionError:
        pass
    try:
        socket.socket()
        raise AssertionError("network permitted")
    except PermissionError:
        pass


async def child():
    assert "OPENAI_API_KEY" not in os.environ
    assert "SYNCRAI_WORKFLOW_DATABASE_FILE" not in os.environ
    env = BusinessSubmissionV4.model_validate_json(sys.stdin.buffer.readline())
    source = next(d for d in env.documents if d.profile == "pdf")
    proxy = ExtractionProxy()
    await asyncio.to_thread(lambda: None)
    isolate()
    blocked()
    await asyncio.to_thread(blocked)
    record = await proxy(env, source)
    print(
        canonical(dict(kind="completed", record=record.model_dump(mode="json"))),
        flush=True,
    )


async def main():
    envelope, _, store, client, broker = setup()
    root = str(Path(__file__).resolve().parents[2])
    process = await asyncio.create_subprocess_exec(
        sys.executable,
        "-I",
        "-c",
        "import sys;sys.path.insert(0,"
        + repr(root)
        + ");from tests.extraction.linux_broker_probe import child;"
        "import asyncio;asyncio.run(child())",
        stdin=asyncio.subprocess.PIPE,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        env={"LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"},
    )
    try:
        process.stdin.write(canonical(envelope).encode() + b"\n")
        await process.stdin.drain()
        async with asyncio.timeout(30):
            line = await process.stdout.readline()
            reply = await broker.handle(json.loads(line))
            process.stdin.write(canonical(reply).encode() + b"\n")
            await process.stdin.drain()
            process.stdin.close()
            final = json.loads(await process.stdout.readline())
            assert final["kind"] == "completed" and final["record"] == store.result
            await process.wait()
        errors = await process.stderr.read()
        assert process.returncode == 0 and not errors, errors.decode()
        assert store.reservations == client.responses.create.await_count == 1
        print(
            "PASS real Linux extraction proxy/broker SDK mock, TSYNC file/network "
            "denial and scrubbed child environment"
        )
    finally:
        if process.returncode is None:
            process.kill()
        await process.wait()


async def worker_probe(outage=False):
    from src.durable_worker import Worker

    envelope, _, store, client, broker = setup()
    terminal = {}
    if outage:
        client.responses.create.side_effect = ValueError("synthetic offline outage")

    def fenced(function, job, **params):
        if function in {"finish", "fail"}:
            terminal.update(kind=function, **params)
        return True

    progress = []
    store.progress_ready = lambda: True
    store.record_progress = lambda job, seq, stages: (
        progress.append((seq, stages)) or True
    )
    store.fenced = fenced
    store.extraction_heartbeat = lambda *args, **kwargs: None
    worker = Worker(
        store,
        business_enabled=True,
        extraction_enabled=True,
        extraction_api_key="synthetic-test-key",
        extraction_allowed_models=["gpt-6-luna"],
        extraction_client=client,
        extraction_parser=broker.parser,
    )
    job = dict(
        generation=str(envelope.request.extraction_generation),
        input_payload=envelope.model_dump(mode="json"),
    )
    await worker.execute(job)
    assert terminal.get("kind") == "finish", terminal
    result = json.loads(terminal["result"])
    assert result["provider_attempts"] == 1 and len(result["case_findings"]) == 3
    assert client.responses.create.await_count == store.reservations == 1
    assert progress and {s["stage"] for s in progress[-1][1]} == {
        "extraction",
        "matching",
        "reconciliation",
        "outcomes",
    }
    assert next(s for s in progress[-1][1] if s["stage"] == "extraction")["state"] == (
        "failed" if outage else "completed"
    )
    assert all(
        s["state"] == "completed" for s in progress[-1][1] if s["stage"] != "extraction"
    )
    if not outage:
        terminal.clear()
        progress.clear()
        await worker.execute(job)
        assert terminal.get("kind") == "finish", terminal
        assert client.responses.create.await_count == store.reservations == 1
        assert json.loads(terminal["result"])["provider_attempts"] == 0
        assert progress
    print(
        "PASS real Linux v4 worker/isolated child, mixed pipeline and "
        "independent supervisor replay"
    )


if __name__ == "__main__":
    asyncio.run(main())
    asyncio.run(worker_probe())
    asyncio.run(worker_probe(outage=True))
