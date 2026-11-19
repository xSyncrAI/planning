"""045 real Compose acceptance on a uniquely owned project. No external targets."""

import json
import signal
import sys
import time
import urllib.error
import urllib.request
from uuid import uuid4

from localdev.connectivity_smoke import ROOT, Harness


def run():
    h = Harness()
    report = ROOT / "output/workflow-smoke" / f"{h.project}.json"
    report.parent.mkdir(parents=True, exist_ok=True)
    result = 1
    try:
        print("Workflow acceptance project: " + h.project, flush=True)
        h.stage = "build"
        h.compose("build", "workflow", "workflow-worker", "admin", timeout=900)
        h.created = True
        h.stage = "prepare"
        h.compose("run", "--rm", "--no-deps", "admin", "prepare", "--verification")
        before = {
            p.name: p.read_bytes()
            for p in h.private.iterdir()
            if p.name in {"workflow-service-secret", "runtime-workflow.json"}
        }
        h.compose("run", "--rm", "--no-deps", "admin", "prepare", "--verification")
        assert before == {
            p.name: p.read_bytes() for p in h.private.iterdir() if p.name in before
        }
        h.compose("up", "-d", "--wait", "--wait-timeout", "120", "postgres")
        h.compose("run", "--rm", "--no-deps", "admin", "initialize")
        h.compose(
            "up", "-d", "--wait", "--wait-timeout", "120", "workflow", "workflow-worker"
        )
        base = h.mapping("workflow", 8001)
        secret = (h.private / "workflow-service-secret").read_text().strip()

        def http(path, body=None, auth=True):
            headers = {"Content-Type": "application/json"}
            if auth:
                headers["Authorization"] = "Bearer " + secret
            req = urllib.request.Request(
                base + path,
                data=json.dumps(body).encode() if body is not None else None,
                headers=headers,
            )
            deadline = time.monotonic() + 15
            while True:
                try:
                    with urllib.request.urlopen(req, timeout=5) as r:
                        return r.status, json.load(r)
                except urllib.error.HTTPError as exc:
                    return exc.code, json.load(exc)
                except (urllib.error.URLError, ConnectionError):
                    if time.monotonic() >= deadline:
                        raise
                    time.sleep(0.2)

        assert http("/health/ready")[0] == 200
        sample = json.loads(
            (ROOT / "agentic-workflow/examples/business-request.json").read_text()
        )
        sample["metadata"]["request_id"] = str(uuid4())
        payload = dict(transport_version="durable-skeleton-v1", input=sample)
        assert http("/internal/v1/runs", payload, auth=False)[0] == 401
        status, accepted = http("/internal/v1/runs", payload)
        assert status == 202
        path = accepted["status_url"]
        deadline = time.monotonic() + 30
        while True:
            status, output = http(path)
            assert status == 200
            if output["state"] == "completed":
                break
            assert output["state"] != "failed"
            if time.monotonic() > deadline:
                raise AssertionError("completion deadline")
            time.sleep(0.2)
        assert output["result"]["analysis"]["clearance_eligible"] is False
        h.passed("authenticated durable HTTP and real consumer completion")
        h.compose("restart", "workflow", "workflow-worker")
        h.compose(
            "up", "-d", "--wait", "--wait-timeout", "120", "workflow", "workflow-worker"
        )
        base = h.mapping("workflow", 8001)
        assert http(path)[1]["result"] == output["result"]
        assert http("/internal/v1/runs", payload)[1]["job_id"] == accepted["job_id"]
        h.passed("restart retains result and idempotency")
        ids = h.compose("ps", "-q", "workflow", "workflow-worker", capture=True).split()
        info = json.loads(h.command(["docker", "inspect", *ids], capture=True))
        for c in info:
            service = c["Config"]["Labels"]["com.docker.compose.service"]
            destinations = {m["Destination"] for m in c["Mounts"]}
            assert destinations == (
                {"/run/secrets/workflow_runtime", "/run/secrets/workflow_service"}
                if service == "workflow"
                else {"/run/secrets/workflow_runtime"}
            )
            assert all(not m["RW"] for m in c["Mounts"])
            assert not any(
                "PASSWORD=" in x or "ADMIN_URL=" in x for x in c["Config"]["Env"]
            )
            if service == "workflow-worker":
                assert not c["HostConfig"]["PortBindings"]
        h.passed("runtime-only mounts and unpublished worker")
        h.compose("stop", "workflow-worker")
        # Stale heartbeat must report an outage while liveness remains healthy.
        h.compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--entrypoint",
            "python",
            "admin",
            "-c",
            "from localdev.manage import target,admin_url;import psycopg; "
            "t=target(); c=psycopg.connect(admin_url(t),autocommit=True); "
            'c.execute("UPDATE workflow.workers SET '
            "heartbeat_at=clock_timestamp()-interval '61 seconds'\");c.close()",
        )
        assert http("/health/ready")[0] == 503
        assert http("/health/live")[0] == 200
        h.compose("up", "-d", "--wait", "--wait-timeout", "120", "workflow-worker")
        assert http("/health/ready")[0] == 200
        h.passed("worker outage readiness and restart recovery")
        for fault in ("transient", "crash", "exhaust"):
            h.compose("stop", "workflow-worker")
            sample["metadata"]["request_id"] = str(uuid4())
            status, fixture = http("/internal/v1/runs", payload)
            assert status == 202
            h.compose(
                "run",
                "--rm",
                "--no-deps",
                "-T",
                "--entrypoint",
                "python",
                "admin",
                "-m",
                "localdev.workflow_control",
                fault,
                sample["metadata"]["request_id"],
            )
            h.compose("up", "-d", "--wait", "--wait-timeout", "120", "workflow-worker")
            deadline = time.monotonic() + 30
            while True:
                status, recovered = http(fixture["status_url"])
                assert status == 200
                if recovered["state"] in ("completed", "failed"):
                    break
                assert time.monotonic() < deadline
                time.sleep(0.2)
            if fault == "exhaust":
                assert recovered["state"] == "failed"
                assert recovered["terminal_error"] == "lease_expired_attempt_limit"
                assert recovered["attempt_count"] == 3
            else:
                assert recovered["state"] == "completed"
                assert recovered["attempt_count"] == 2
            h.passed("controlled " + fault + " recovery")
        # Diagnostic compatibility is exercised through the same real workflow image.
        status, demo = http(
            "/internal/v1/demo-runs",
            {
                "schema_version": "1.0",
                "request_id": str(uuid4()),
                "message": "  Hello   xSyncrAI ",
            },
            auth=False,
        )
        assert status == 200 and demo["normalized_message"] == "Hello xSyncrAI"
        h.passed("synchronous diagnostic compatibility")
        result = 0
    except Exception as exc:
        print(
            "FAIL "
            + h.stage
            + ": "
            + type(exc).__name__
            + "; private logs: "
            + str(h.private),
            flush=True,
        )
    finally:
        try:
            h.cleanup()
        except Exception:
            result = 1
            print("FAIL owned cleanup: " + str(h.private), flush=True)
        report.write_text(
            json.dumps(
                dict(project=h.project, exit_code=result, stages=h.results), indent=2
            )
            + "\n"
        )
        print("Summary: " + str(report.relative_to(ROOT)), flush=True)
    return result


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(130))
    raise SystemExit(run())
