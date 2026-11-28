"""Fault controls must fail honestly and release resources without leaking evidence."""

import asyncio
import json
import threading

import httpx
import pytest
from scripts import recovery_proxy, recovery_runtime
from scripts import verify_workflow_recovery as recovery
from scripts.recovery_network import guarded_connect
from scripts.verify_workflow_recovery import Acceptance, Report, wait


def test_boundary_timeout_and_observation():
    assert wait(lambda: "observed", timeout=0) == "observed"
    with pytest.raises(TimeoutError, match="not observed"):
        wait(lambda: False, timeout=0)


def test_provider_connection_fails_before_dispatch():
    calls = []

    def connect(connection, address):
        calls.append(address)

    with pytest.raises(AssertionError, match="external network forbidden"):
        guarded_connect(connect, None, ("api.openai.com", 443))
    assert calls == []
    guarded_connect(connect, None, ("127.0.0.1", 5432))
    assert calls == [("127.0.0.1", 5432)]


def test_report_retains_incomplete_scenarios_and_sanitizes_failure(
    tmp_path, monkeypatch
):
    monkeypatch.setattr("scripts.verify_workflow_recovery.ROOT", tmp_path)
    monkeypatch.setattr("scripts.verify_workflow_recovery.source_identity", lambda: {})
    report = Report("test")

    def fail():
        raise ValueError("secret credential and evidence")

    with pytest.raises(ValueError):
        report.record("R01", fail)
    data = json.loads(report.path.read_text())
    assert data["scenarios"]["R01"] == {"status": "failed", "error": "ValueError"}
    assert data["scenarios"]["R02"]["status"] == "pending"
    assert "credential" not in report.path.read_text()


def test_gate_releases_and_records_observation(tmp_path, monkeypatch):
    monkeypatch.setattr(recovery_runtime, "Path", lambda _: tmp_path)
    (tmp_path / "execute").touch()

    async def exercise():
        task = asyncio.create_task(recovery_runtime.gate("execute", "request"))
        await asyncio.sleep(0.01)
        assert (tmp_path / "execute.request.observed").exists()
        (tmp_path / "execute").unlink()
        await asyncio.wait_for(task, 1)

    asyncio.run(exercise())


def test_observation_cannot_use_another_requests_marker(tmp_path, monkeypatch):
    acceptance = Acceptance.__new__(Acceptance)
    acceptance.faults = tmp_path
    acceptance.last_request = "new"
    (tmp_path / "execute.old.observed").touch()

    def inspect(predicate, **kwargs):
        assert not predicate()
        (tmp_path / "execute.new.observed").touch()
        assert predicate()

    monkeypatch.setattr(recovery, "wait", inspect)
    acceptance.observed("execute")


def test_proxy_drops_only_successful_armed_commit(monkeypatch):
    real_client = httpx.Client
    requests = []

    def respond(request):
        requests.append(request)
        return httpx.Response(202, json={"id": "committed"})

    monkeypatch.setattr(
        recovery_proxy.httpx,
        "Client",
        lambda **kwargs: real_client(transport=httpx.MockTransport(respond)),
    )
    server = recovery_proxy.Server(("127.0.0.1", 0))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        with real_client(
            base_url=f"http://127.0.0.1:{server.server_port}", trust_env=False
        ) as client:
            client.post("/_recovery", json={"path": "/internal/v1/business-runs"})
            with pytest.raises(httpx.RemoteProtocolError):
                client.post("/internal/v1/business-runs", json={"id": "same"})
            assert len(requests) == 1
            assert client.get("/_recovery").json() == {"armed": None, "dropped": 1}
            assert client.post(
                "/internal/v1/business-runs", json={"id": "same"}
            ).json() == {"id": "committed"}
            assert requests[0].content == requests[1].content
    finally:
        server.shutdown()
        server.server_close()
        thread.join(2)


def test_cleanup_releases_gates_even_without_setup(tmp_path):
    calls = []

    class Project:
        name = "owned-test"

        def compose(self, *args):
            calls.append(args)
            raise RuntimeError("cleanup failed")

    acceptance = Acceptance(Project(), tmp_path, None)
    acceptance.gate("execute", True)
    acceptance.gate("promote", True)
    with pytest.raises(RuntimeError, match="cleanup failed"):
        acceptance.cleanup()
    assert not (acceptance.faults / "execute").exists()
    assert not (acceptance.faults / "promote").exists()
    assert calls == [("down", "--volumes", "--remove-orphans", "--rmi", "local")]


@pytest.mark.parametrize("cleanup_fails", [False, True])
def test_runner_partial_setup_is_nonzero_and_always_cleans(
    tmp_path, monkeypatch, cleanup_fails
):
    monkeypatch.setattr(recovery, "ROOT", tmp_path)
    monkeypatch.setattr(recovery, "source_identity", lambda: {})
    monkeypatch.setattr(
        recovery, "Project", lambda *args: type("Owned", (), {"name": "owned"})()
    )
    cleaned = []

    class Partial:
        def __init__(self, *args):
            pass

        def setup(self):
            raise ValueError("private setup failure")

        def cleanup(self):
            cleaned.append(True)
            if cleanup_fails:
                raise RuntimeError("private cleanup failure")

    monkeypatch.setattr(recovery, "Acceptance", Partial)
    assert recovery.run() == 1
    assert cleaned == [True]
    report = json.loads(
        next((tmp_path / "output/workflow-recovery").glob("*.json")).read_text()
    )
    assert report["cleanup"] == ("failed" if cleanup_fails else "passed")
    assert all(s["status"] == "pending" for s in report["scenarios"].values())
    assert "private" not in json.dumps(report)
