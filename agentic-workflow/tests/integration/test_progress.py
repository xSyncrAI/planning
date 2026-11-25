"""Real stage instrumentation without provider calls."""

import asyncio
import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

from src.contracts.progress import StageFrame
from src.stage_progress import Reporter, Tracker
from src.workflows.business_pipeline import BusinessPipeline
from tests.integration.helpers import envelope


def test_real_stage_events_and_membership():
    request = envelope()
    frames = []
    result = BusinessPipeline(progress=Reporter(frames.append))(request)
    tracker = Tracker(request)
    for f in frames:
        tracker.accept(f)
    assert set(tracker.stages) == {
        "extraction",
        "matching",
        "reconciliation",
        "outcomes",
    }
    assert all(s.state == "completed" for s in tracker.stages.values())
    assert result.provider_attempts == 0
    with pytest.raises(ValueError, match="out_of_order"):
        tracker.accept(frames[-1])
    with pytest.raises(ValueError, match="unknown_progress_member"):
        Tracker(request).accept(
            StageFrame(
                sequence=1,
                stage="matching",
                state="running",
                completed=0,
                total=1,
                member_id=uuid4(),
            ).model_dump(mode="json")
        )


def test_deterministic_child_streams_progress_and_one_terminal_result():
    request = envelope()
    run = subprocess.run(
        [sys.executable, "-m", "src.durable_child", "--progress"],
        input=request.model_dump_json().encode(),
        capture_output=True,
        check=True,
        cwd=Path(__file__).resolve().parents[2],
    )
    assert not run.stderr
    frames = [json.loads(line) for line in run.stdout.splitlines()]
    assert frames[-1]["kind"] == "completed"
    assert all(f["kind"] == "progress" for f in frames[:-1])
    assert [
        f["stage"]
        for f in frames
        if f["kind"] == "progress" and f["state"] == "completed"
    ] == ["extraction", "matching", "reconciliation", "outcomes"]


def test_supervisor_persists_real_stream_before_completion():
    from src.durable_worker import Worker

    request = envelope()

    class Store:
        def __init__(self):
            self.events = []

        def progress_ready(self):
            return True

        def business_heartbeat(self, worker):
            return None

        def record_progress(self, job, sequence, stages):
            self.events.append(("progress", sequence, stages))
            return True

        def fenced(self, fn, job, **kwargs):
            self.events.append((fn, kwargs))
            return True

    store = Store()
    job = dict(
        id=uuid4(),
        lease_token=uuid4(),
        lease_generation=1,
        input_payload=request.model_dump(mode="json"),
    )
    asyncio.run(Worker(store, business_enabled=True).execute(job))
    assert store.events[-1][0] == "finish", store.events
    assert any(e[0] == "progress" for e in store.events)


@pytest.mark.parametrize("mutation", ["member", "order", "oversize", "duplicate"])
def test_supervisor_rejects_invalid_progress_frames(mutation):
    from src.durable_worker import Worker

    request = envelope()
    frame = dict(
        kind="progress",
        sequence=1,
        stage="extraction",
        state="running",
        completed=0,
        total=len(request.context.registry),
    )
    if mutation == "member":
        frame["member_id"] = str(uuid4())
    if mutation == "order":
        frame["stage"] = "outcomes"
    if mutation == "oversize":
        frame["padding"] = "x" * 4096
    frames = [frame, frame] if mutation == "duplicate" else [frame]
    code = "import sys;sys.stdin.buffer.read();" + ";".join(
        "print(" + repr(json.dumps(f)) + ",flush=True)" for f in frames
    )

    class Store:
        def __init__(self):
            self.terminal = None

        def progress_ready(self):
            return True

        def record_progress(self, *args):
            return True

        def fenced(self, fn, job, **kw):
            if fn in {"fail", "finish"}:
                self.terminal = (fn, kw)
            return True

    store = Store()
    asyncio.run(
        Worker(
            store, business_enabled=True, command=[sys.executable, "-c", code]
        ).execute(dict(input_payload=request.model_dump(mode="json")))
    )
    assert (
        store.terminal[0] == "fail"
        and store.terminal[1]["error"] == "invalid_child_output"
    )
