"""045 verification: only harness-owned PostgreSQL, no external reset target."""

import asyncio
import json
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from alembic import command

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate

ROOT = Path(__file__).resolve().parents[1]


def run(cluster):
    sys.path.insert(0, str(ROOT / "agentic-workflow"))
    from fastapi.testclient import TestClient
    from src.apis import create_app
    from src.config import Settings
    from src.contracts.durable import RunSubmission
    from src.database import DatabaseSettings
    from src.durable_store import Conflict, DurableStore
    from src.durable_worker import Worker

    t = cluster.target
    store = DurableStore(
        DatabaseSettings(
            url=t.url("workflow").render_as_string(hide_password=False),
            capability="workflow",
        )
    )
    sample = json.loads(
        (ROOT / "agentic-workflow/examples/business-request.json").read_text()
    )

    def request():
        value = json.loads(json.dumps(sample))
        value["metadata"]["request_id"] = str(uuid4())
        return RunSubmission.model_validate_json(
            json.dumps(dict(transport_version="durable-skeleton-v1", input=value))
        )

    def expire(job):
        with cluster.admin() as c:
            c.execute(
                "UPDATE workflow.jobs SET "
                "lease_expires_at=clock_timestamp()-interval '1 second' WHERE "
                "id=%s",
                (job["id"],),
            )

    def eligible(job):
        with cluster.admin() as c:
            c.execute(
                "UPDATE workflow.jobs SET available_at=clock_timestamp()-interval "
                "'1 second' WHERE id=%s",
                (job["id"],),
            )

    def clear():
        with cluster.admin() as c:
            c.execute("DELETE FROM workflow.job_attempts")
            c.execute("DELETE FROM workflow.jobs")

    try:
        req = request()
        with ThreadPoolExecutor(2) as pool:
            both = list(pool.map(lambda _: store.enqueue(req), range(2)))
        assert both[0].job_id == both[1].job_id
        changed = req.model_dump(mode="json")
        changed["input"]["metadata"]["batch_context_version"] = "2"
        try:
            store.enqueue(RunSubmission.model_validate_json(json.dumps(changed)))
            raise AssertionError("changed payload accepted")
        except Conflict:
            pass
        # Two real runtime sessions, not the single-connection pool.
        other = DurableStore(store.settings)
        try:
            with ThreadPoolExecutor(2) as pool:
                claims = list(pool.map(lambda s: s.claim(), [store, other]))
            job = next(x for x in claims if x)
            assert len([x for x in claims if x]) == 1
        finally:
            other.close()
        assert not store.fenced("renew", dict(job, lease_token=uuid4()), progress="{}")
        assert not store.fenced("renew", dict(job, lease_generation=999), progress="{}")
        assert store.fenced("renew", job, progress='{"stage":"executing"}')
        expire(job)
        for op, kw in [
            ("renew", dict(progress="{}")),
            ("observe", dict(observations="{}")),
            ("finish", dict(result="{}")),
            ("fail", dict(error="provider_unavailable", retryable=True)),
        ]:
            assert not store.fenced(op, job, **kw)
        assert store.claim() is None  # recovery schedules future work
        status = store.status(req.input.metadata.request_id)
        assert status.state == "queued" and status.attempt_count == 1
        assert status.available_at.timestamp() > time.time() + 3
        eligible(job)
        second = store.claim()
        assert second["attempt_count"] == 2
        assert not store.fenced("finish", job, result="{}")
        assert store.fenced(
            "fail", second, error="provider_unavailable", retryable=True
        )
        assert (
            store.status(req.input.metadata.request_id).available_at.timestamp()
            > time.time() + 13
        )
        eligible(job)
        third = store.claim()
        assert third["attempt_count"] == 3
        expire(third)
        assert store.claim() is None
        status = store.status(req.input.metadata.request_id)
        assert (
            status.state == "failed"
            and status.terminal_error == "lease_expired_attempt_limit"
        )
        assert (
            len(status.attempts) == 3 and not status.attempts[0].observations.complete
        )
        assert store.enqueue(req).state == "failed"
        print(
            "PASS enqueue replay/conflict, competing claims, fencing and "
            "delayed/exhausted recovery"
        )
        clear()
        # Locked head skips to another eligible job.
        a, b = request(), request()
        store.enqueue(a)
        store.enqueue(b)
        with cluster.admin() as c:
            c.execute("BEGIN")
            c.execute(
                "SELECT * FROM workflow.jobs WHERE request_id=%s FOR UPDATE",
                (a.input.metadata.request_id,),
            )
            j = store.claim()
            assert str(j["request_id"]) == b.input.metadata.request_id
            c.execute("ROLLBACK")
        # Runtime cannot bypass guarded functions or mutate frozen snapshots.
        from sqlalchemy.exc import DBAPIError

        for query in [
            "UPDATE workflow.jobs SET state='queued'",
            "DELETE FROM workflow.jobs",
            "SELECT * FROM app.cases",
        ]:
            try:
                store.operation(query)
                raise AssertionError("runtime authority escaped")
            except DBAPIError:
                pass
        try:
            with cluster.admin() as c:
                c.execute("UPDATE workflow.jobs SET input_payload='{}'")
            raise AssertionError("mutable input")
        except Exception as exc:
            assert "immutable job input" in str(exc)
        clear()
        print("PASS locked-row skipping, immutable inputs and runtime role isolation")
        # Lock acquisition can cross expiry: every write rechecks database time.
        for operation, arguments in [
            ("renew", dict(progress="{}")),
            ("observe", dict(observations="{}")),
            ("finish", dict(result="{}")),
            ("fail", dict(error="provider_unavailable", retryable=True)),
        ]:
            clear()
            fixture = request()
            store.enqueue(fixture)
            held = store.claim()
            with cluster.admin() as c:
                c.execute(
                    "UPDATE workflow.jobs SET lease_expires_at="
                    "clock_timestamp()+interval '200 milliseconds' WHERE id=%s",
                    (held["id"],),
                )
                c.execute("BEGIN")
                c.execute(
                    "SELECT id FROM workflow.jobs WHERE id=%s FOR UPDATE", (held["id"],)
                )
                with ThreadPoolExecutor(1) as pool:
                    pending = pool.submit(store.fenced, operation, held, **arguments)
                    time.sleep(0.4)
                    c.execute("COMMIT")
                    assert pending.result() is False
        clear()
        print("PASS lock-wait expiry rejects renewal, observations, result and retry")
        # Real API configuration and independent restart over retained database.
        with tempfile.TemporaryDirectory(prefix="xs045-") as tmp:
            private = Path(tmp)
            cred = t.credentials["workflow"]
            db = private / "workflow.json"
            db.write_text(
                json.dumps(
                    dict(
                        host=t.host,
                        port=t.port,
                        database=t.database,
                        capability="workflow",
                        **cred,
                    )
                )
            )
            secret = private / "service-secret"
            secret.write_text("a" * 64)
            settings = Settings(
                _env_file=None,
                durable_enabled=True,
                database_file=str(db),
                service_secret_file=str(secret),
            )
            headers = {"Authorization": "Bearer " + "a" * 64}
            with TestClient(create_app(settings)) as client:
                req = request()
                payload = req.model_dump(mode="json")
                assert client.post("/internal/v1/runs", json=payload).status_code == 401
                assert (
                    client.post(
                        "/internal/v1/runs",
                        headers=headers,
                        content=b"x" * (1024 * 1024 + 1),
                    ).status_code
                    == 413
                )
                bad = {**payload, "labels": True}
                assert (
                    client.post(
                        "/internal/v1/runs", headers=headers, json=bad
                    ).status_code
                    == 422
                )
                response = client.post(
                    "/internal/v1/runs", headers=headers, json=payload
                )
                assert response.status_code == 202, response.text
                assert (
                    client.get(
                        "/internal/v1/runs/" + str(uuid4()), headers=headers
                    ).status_code
                    == 404
                )
                assert client.get("/health/live").status_code == 200
                # One real child execution, driven by supervisor and committed DB state.
                job = store.claim()
                asyncio.run(Worker(store).execute(job))
                r = client.get(
                    "/internal/v1/runs/" + req.input.metadata.request_id,
                    headers=headers,
                )
                assert r.status_code == 200, r.text
                assert r.json()["state"] == "completed", r.text
                assert r.json()["result"]["analysis"]["clearance_eligible"] is False
                assert "lease_token" not in r.text and "input_payload" not in r.text
                assert r.json()["attempts"][0]["observations"]["complete"]
                store.heartbeat(uuid4())
                assert client.get("/health/ready").status_code == 200
            with TestClient(create_app(settings)) as client:
                assert (
                    client.get(
                        "/internal/v1/runs/" + req.input.metadata.request_id,
                        headers=headers,
                    ).json()["state"]
                    == "completed"
                )
            print(
                "PASS authenticated bounded HTTP, real child completion, status "
                "redaction and API restart persistence"
            )
        clear()
        # Blocked process renews independently. Admin expiry simulates lease loss.
        req = request()
        store.enqueue(req)
        job = store.claim()

        async def blocked():
            w = Worker(
                store,
                command=[sys.executable, "-I", "-c", "import time;time.sleep(30)"],
                heartbeat_seconds=0.1,
            )
            task = asyncio.create_task(w.execute(job))
            await asyncio.sleep(0.4)
            with cluster.admin() as c:
                expiry = c.execute(
                    "SELECT lease_expires_at FROM workflow.jobs WHERE id=%s",
                    (job["id"],),
                ).fetchone()[0]
                assert expiry > job["lease_expires_at"]
            expire(job)
            await asyncio.wait_for(task, 4)

        asyncio.run(blocked())
        assert (
            store.status(req.input.metadata.request_id).state == "running"
        )  # no obsolete result/failure writes
        print(
            "PASS blocked-child independent renewal, committed visibility and "
            "lease-loss termination"
        )
    finally:
        store.close()


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(
            cluster.target,
            cluster.admin_url(),
            revisions={
                "app": "app_0001",
                "workflow": "wf_0001",
                "evaluation": "eval_0001",
            },
        )
        # Exercise the 045 empty roundtrip at its own revision. Later telemetry
        # migrations deliberately refuse downgrade even on an empty target;
        # the populated forward upgrade to current head is checked below.
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO "
                "workflow.jobs(id,request_id,organization_id,case_id,"
                "input_payload,input_fingerprint,schema_version,"
                "business_pack_id,pack_version,attempt_limit) "
                "VALUES(%s,%s,%s,%s,'{}',%s,'1','p','1',4)",
                (uuid4(), uuid4(), uuid4(), uuid4(), "a" * 64),
            )
        try:
            migrate(cluster.target, "workflow", "wf_0002")
            raise AssertionError("incompatible rows accepted")
        except Exception as exc:
            assert "attempt limits exceed three" in str(exc)
        with cluster.admin() as c:
            c.execute("DELETE FROM workflow.jobs")
        migrate(cluster.target, "workflow", "wf_0002")
        command.downgrade(configuration(cluster.target, "workflow"), "wf_0001")
        migrate(cluster.target, "workflow", "wf_0002")
        with cluster.admin() as c:
            retained = uuid4()
            c.execute(
                "INSERT INTO workflow.jobs(id,request_id,organization_id,case_id,"
                "input_payload,input_fingerprint,schema_version,business_pack_id,"
                "pack_version,state,result) "
                "VALUES(%s,%s,%s,%s,%s::jsonb,%s,'1','p','1','completed','{\"retained\":true}')",
                (
                    retained,
                    uuid4(),
                    uuid4(),
                    uuid4(),
                    json.dumps({"transport_version": "durable-skeleton-v1"}),
                    "a" * 64,
                ),
            )
            before = c.execute(
                "SELECT input_payload,result FROM workflow.jobs WHERE id=%s",
                (retained,),
            ).fetchone()
        migrate(cluster.target, "workflow")
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT input_payload,result FROM workflow.jobs WHERE id=%s",
                    (retained,),
                ).fetchone()
                == before
            )
            assert (
                c.execute(
                    "SELECT job_kind FROM workflow.jobs WHERE id=%s", (retained,)
                ).fetchone()[0]
                == "skeleton"
            )
            c.execute("DELETE FROM workflow.jobs WHERE id=%s", (retained,))
        print(
            "PASS populated wf_0002 to wf_0003 preserves skeleton "
            "input and result bytes"
        )
        print(
            "PASS baseline upgrade, preflight rollback, disposable downgrade "
            "and frozen catalog checks"
        )
        # Separate persisted output capacities, including PostgreSQL JSON spacing.
        with cluster.admin() as c:
            for business in (False, True):
                jid, request, org, case, token = (uuid4() for _ in range(5))
                payload = {
                    "transport_version": "durable-business-v2"
                    if business
                    else "durable-skeleton-v1"
                }
                c.execute(
                    "INSERT INTO workflow.jobs(id,request_id,organization_id,case_id,"
                    "input_payload,input_fingerprint,schema_version,business_pack_id,"
                    "pack_version,state,lease_token,lease_generation,lease_expires_at) "
                    "VALUES(%s,%s,%s,%s,%s::jsonb,%s,'1','p','1','running',"
                    "%s,1,clock_timestamp()+interval '60 seconds')",
                    (jid, request, org, case, json.dumps(payload), "a" * 64, token),
                )
                output = {
                    **payload,
                    "request_id": str(request),
                    "organization_id": str(org),
                    "case_id": str(case),
                    "padding": "x" * (4 * 1024 * 1024),
                }
                if business:
                    assert c.execute(
                        "SELECT workflow.finish(%s,%s,1,%s::jsonb)",
                        (jid, token, json.dumps(output)),
                    ).fetchone()[0]
                else:
                    try:
                        c.execute(
                            "SELECT workflow.finish(%s,%s,1,%s::jsonb)",
                            (jid, token, json.dumps(output)),
                        )
                    except Exception as exc:
                        assert "invalid output" in str(exc)
                    else:
                        raise AssertionError("skeleton output capacity expanded")
                c.execute("DELETE FROM workflow.jobs WHERE id=%s", (jid,))
        print("PASS business output exceeds 4MiB while skeleton output remains bounded")
        run(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
