"""Owned PostgreSQL + isolated Linux child + offline SDK, including restart reuse."""

# Synthetic records remain readable. Driver diagnostics stay private.
# ruff: noqa: BLE001
import asyncio
import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agentic-workflow"))

import httpx
from openai import AsyncOpenAI
from src.csv_worker import CsvReconciliationWorker, CsvTaskWorker
from src.database import DatabaseSettings
from src.durable_store import DurableStore
from src.large_csv_store import CsvStore
from tests.large_csv.test_broker import parent
from tests.matching.test_agent import message, response
from tests.matching.test_broker import final

from database.cluster import DisposableCluster
from database.manage import initialize


async def run(cluster, names):
    endpoint = (
        await asyncio.to_thread(
            subprocess.check_output,
            ["docker", "context", "inspect", "--format", "{{.Endpoints.docker.Host}}"],
            text=True,
        )
    ).strip()
    image = (
        await asyncio.to_thread(
            subprocess.check_output,
            [
                "docker",
                "image",
                "inspect",
                "xsyncrai-demo-workflow-worker:latest",
                "--format",
                "{{.Id}}",
            ],
            text=True,
        )
    ).strip()
    count = 100 if "--hundred" in sys.argv else 4
    snapshot = parent(count=count, ambiguous=count != 100)
    expected_calls = 0 if count == 100 else 1
    settings = DatabaseSettings(
        url=cluster.target.url("workflow").render_as_string(hide_password=False),
        capability="workflow",
    )
    store = DurableStore(settings)
    calls = []

    class Queue(CsvStore):
        interrupted = False

        def matching(self, function, job, **extra):
            result = super().matching(function, job, **extra)
            if function == "matching_complete" and result and not self.interrupted:
                self.interrupted = True
                # Lose task ownership after the provider investigation committed,
                # before the child-stage receipt can be committed.
                with cluster.admin() as connection:
                    connection.execute(
                        "UPDATE workflow.csv_tasks SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE id=%s",
                        (job["id"],),
                    )
            return result

    queue = Queue(store)
    try:
        batch = queue.enqueue(snapshot)

        def handler(request):
            body = json.loads(request.content)
            calls.append(body)
            summary = json.loads(body["input"][0]["content"])
            return httpx.Response(200, json=response([message(final(summary))]))

        async with AsyncOpenAI(
            api_key="offline-key",
            max_retries=0,
            http_client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
        ) as client:
            for iteration in range((count + 2) // 3 + 3):
                status = queue.status(snapshot.organization_id, batch)
                if all(task["state"] == "completed" for task in status["tasks"]):
                    break
                job = queue.claim()
                if job is None:
                    with cluster.admin() as connection:
                        connection.execute(
                            "UPDATE workflow.csv_tasks SET available_at=clock_timestamp()-interval '1 second' WHERE parent_id=%s AND state='queued'",
                            (batch,),
                        )
                    job = queue.claim()
                assert job is not None
                name = "xs-csv-child-" + uuid4().hex
                names.append(name)
                command = [
                    "docker",
                    "--host",
                    endpoint,
                    "run",
                    "--rm",
                    "-i",
                    "--name",
                    name,
                    "--label",
                    "org.xsyncrai.csv-test=" + name,
                    "--network",
                    "none",
                    "--read-only",
                    "--tmpfs",
                    "/tmp:rw,noexec,nosuid,size=16m",
                    "--cap-drop",
                    "ALL",
                    "--security-opt",
                    "no-new-privileges",
                    "--mount",
                    "type=bind,src="
                    + str(ROOT / "agentic-workflow/src")
                    + ",dst=/app/src,readonly",
                    image,
                    "python",
                    "-m",
                    "src.csv_child",
                ]
                worker = CsvTaskWorker(
                    queue,
                    api_key="offline-key",
                    allowed_models=["test-model"],
                    client=client,
                    command=command,
                    heartbeat_seconds=5,
                )
                await worker.execute(job)
                if (iteration + 1) % 5 == 0:
                    print("CSV matching tasks executed",iteration+1,flush=True)
                state = queue.status(snapshot.organization_id, batch)
                if any(task["state"] == "failed" for task in state["tasks"]):
                    print(
                        "CSV child coded failure",
                        worker.last_child_failure,
                        worker.last_failure_type,
                        flush=True,
                    )
                    raise AssertionError("CSV child task failed")
            status = queue.status(snapshot.organization_id, batch)
            assert all(task["state"] == "completed" for task in status["tasks"])
        reconciliation = queue.claim_reconciliation()
        assert reconciliation is not None
        name = "xs-csv-reconcile-" + uuid4().hex
        names.append(name)
        recon_command = list(command)
        recon_command[recon_command.index("--name") + 1] = name
        recon_command[recon_command.index("--label") + 1] = (
            "org.xsyncrai.csv-test=" + name
        )
        recon_command[-1] = "src.csv_reconcile_child"
        final_worker = CsvReconciliationWorker(
            queue, command=recon_command, heartbeat_seconds=5
        )
        await final_worker.execute(reconciliation)
        result = queue.outcome(snapshot.organization_id, batch)
        if result["state"] != "completed":
            print(
                "CSV reconciliation coded failure",
                final_worker.last_child_failure,
                flush=True,
            )
        assert result["state"] == "completed"
        assert len(result["result"]["case_ids"]) == count
        assert result["result"]["provider_attempts"] == expected_calls
        assert queue.claim_reconciliation() is None
        if count == 100:
            core = json.loads(result["result"]["result_json"])
            assert len([c for c in core["checks"] if "price_mismatch" in c["codes"]]) == 10
            assert len(core["investigations"]) == 100
        receipts = queue.receipts(snapshot.organization_id, batch)
        assert sum(len(receipt.observations) for receipt in receipts) == count
        assert len(calls) == expected_calls
        if count != 100:
            assert queue.interrupted
            assert any(task["attempt_count"] == 2 for task in status["tasks"])
        with cluster.admin() as connection:
            assert (
                connection.execute(
                    "SELECT count(*) FROM workflow.csv_matching_calls"
                ).fetchone()[0]
                == expected_calls
            )
        assert queue.claim() is None
        print(
            "PASS CSV worker: real fenced queue, network/filesystem-isolated Linux child, SDK mock, lost-lease restart and paid-call reservation reuse; mocked SDK requests=" + str(expected_calls) + "; zero real provider calls; invoices=" + str(count)
        )
    finally:
        store.close()


def main():
    cluster = DisposableCluster()
    names = []
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url())
        asyncio.run(run(cluster, names))
    finally:
        for name in names:
            check = subprocess.run(
                ["docker", "inspect", name], check=False, capture_output=True, text=True
            )
            if check.returncode == 0:
                item = json.loads(check.stdout)[0]
                if item["Config"]["Labels"].get("org.xsyncrai.csv-test") != name:
                    raise AssertionError("foreign CSV container")
                subprocess.run(
                    ["docker", "rm", "-f", name], check=True, capture_output=True
                )
        cluster.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import tempfile
        import traceback

        with tempfile.NamedTemporaryFile(
            mode="w", prefix="csv-worker-failure-", suffix=".log", delete=False
        ) as diagnostic:
            diagnostic.write(traceback.format_exc())
            print(
                "FAIL CSV worker:",
                type(exc).__name__,
                "private diagnostic:",
                diagnostic.name,
            )
        raise SystemExit(1) from None
