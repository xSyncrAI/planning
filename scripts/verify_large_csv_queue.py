"""Large CSV queue verification against owned PostgreSQL only; no provider calls."""

# SQL and synthetic protocol records remain intact.
# ruff: noqa: C408, BLE001

import runpy
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agentic-workflow"))

from src.contracts.business_transport import canonical
from src.contracts.large_csv import MatchingReceipt
from src.database import DatabaseSettings
from src.durable_store import DurableStore
from src.large_csv_store import CsvStore, LostCsvLease, plan

from database.cluster import DisposableCluster
from database.manage import initialize, migrate


def run(cluster):
    import psycopg

    make_snapshot = runpy.run_path(
        str(ROOT / "backend/tests/test_large_csv_contracts.py")
    )["snapshot"]
    snapshot, parent, tasks = plan(make_snapshot())
    assert len(tasks) == 34
    target = cluster.target
    settings = DatabaseSettings(
        url=target.url("workflow").render_as_string(hide_password=False),
        capability="workflow",
    )
    first, second = DurableStore(settings), DurableStore(settings)
    queues = [CsvStore(first), CsvStore(second)]
    try:
        # The additive migration must preserve every existing health/capability
        # probe, even when no new CSV parent has been admitted.
        first.heartbeat(uuid4())
        assert first.ready()
        first.business_heartbeat(uuid4())
        assert first.business_ready()
        first.matching_heartbeat(uuid4())
        assert first.matching_ready()
        first.extraction_heartbeat(uuid4())
        assert first.extraction_ready() and first.progress_ready()
        queues[0].heartbeat(uuid4())
        assert queues[0].ready()
        with ThreadPoolExecutor(2) as pool:
            ids = list(pool.map(lambda queue: queue.enqueue(snapshot), queues))
        assert ids == [parent, parent]
        state = queues[0].status(snapshot.organization_id, parent)
        assert len(state["tasks"]) == 34
        assert sum(len(task["case_ids"]) for task in state["tasks"]) == 100
        assert queues[0].status(uuid4(), parent) is None
        with ThreadPoolExecutor(2) as pool:
            jobs = list(pool.map(lambda queue: queue.claim(), queues))
        assert jobs[0]["id"] != jobs[1]["id"]
        job = jobs[0]
        retained, _task = queues[0].read(job)
        assert retained == snapshot
        try:
            queues[0].operation(dict(job, lease_token=uuid4()), "renew")
            raise AssertionError("foreign lease accepted")
        except LostCsvLease:
            pass

        def receipt(active):
            _, member = queues[0].read(active)
            observations = [
                dict(
                    case_id=str(c),
                    state="failed",
                    request_json=None,
                    result_json=None,
                    error_code="provider_budget_exhausted",
                )
                for c in member.case_ids
            ]
            return MatchingReceipt.model_validate_json(
                canonical(
                    dict(task=member.model_dump(mode="json"), observations=observations)
                )
            )

        queues[0].finish(job, receipt(job))
        completed_id = job["id"]
        assert queues[0].enqueue(snapshot) == parent
        assert queues[0].status(snapshot.organization_id, parent)["tasks"]
        expired = jobs[1]
        with cluster.admin() as c:
            c.execute(
                "UPDATE workflow.csv_tasks SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE id=%s",
                (expired["id"],),
            )
        try:
            queues[0].finish(expired, receipt(expired))
            raise AssertionError("expired lease accepted")
        except LostCsvLease:
            pass
        # claim recovers expired work, then another eligible task may be claimed.
        next_job = queues[0].claim()
        if next_job:
            queues[0].finish(next_job, receipt(next_job))
        with cluster.admin() as c:
            c.execute(
                "UPDATE workflow.csv_tasks SET available_at=clock_timestamp()-interval '1 second' WHERE id=%s",
                (expired["id"],),
            )
        recovered = None
        while active := queues[0].claim():
            assert active["id"] != completed_id
            if active["id"] == expired["id"]:
                recovered = active
                assert active["lease_generation"] == 2
            queues[0].finish(active, receipt(active))
        assert recovered is not None
        assert queues[0].claim() is None
        assert len(queues[0].receipts(snapshot.organization_id, parent)) == 34
        assert (
            sum(
                t["state"] == "completed"
                for t in queues[0].status(snapshot.organization_id, parent)["tasks"]
            )
            == 34
        )
        assert queues[0].enqueue(snapshot) == parent
        assert queues[0].claim() is None
        with cluster.admin() as c:
            # Even the table owner cannot silently mutate retained evidence.
            for query, args in [
                (
                    "UPDATE workflow.csv_batches SET input_fingerprint=repeat('f',64) WHERE id=%s",
                    (parent,),
                ),
                (
                    "UPDATE workflow.csv_tasks SET state='queued',result=NULL WHERE id=%s",
                    (completed_id,),
                ),
            ]:
                try:
                    c.execute(query, args)
                    raise AssertionError("immutable evidence changed")
                except psycopg.errors.ObjectNotInPrerequisiteState:
                    pass
            c.execute("SET ROLE xs_app")
            for query in (
                "SELECT * FROM workflow.csv_batches",
                "SELECT workflow.claim_csv_task(gen_random_uuid())",
            ):
                try:
                    c.execute(query)
                    raise AssertionError("application acquired workflow authority")
                except psycopg.errors.InsufficientPrivilege:
                    pass
            c.execute("RESET ROLE")
        # A clean second migration check verifies the captured catalog unchanged.
        migrate(target, "workflow")
        print(
            "PASS CSV queue: 100 members/34 tasks, concurrent admission/claims, fenced recovery, immutable receipts, role denial and catalog checks; zero provider calls"
        )
    finally:
        second.close()
        first.close()


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url())
        run(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        # Detailed driver messages can include connection parameters.
        import tempfile
        import traceback

        with tempfile.NamedTemporaryFile(
            mode="w", prefix="csv-queue-failure-", suffix=".log", delete=False
        ) as diagnostic:
            diagnostic.write(traceback.format_exc())
            print(
                "FAIL CSV queue:",
                type(exc).__name__,
                "private diagnostic:",
                diagnostic.name,
            )
        raise SystemExit(1) from None
