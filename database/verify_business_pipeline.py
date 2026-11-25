"""050 verification uses only a harness-owned disposable PostgreSQL instance."""

# SQL remains intact for review.
# ruff: noqa: E501

import json
import tempfile
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import ROOT, initialize
from database.verify_analysis_requests import run


def probe(cluster, client, principal, fixture, source_bytes, *, reject_peer=None):
    from src.analysis_models import Command
    from src.analysis_requests import submit
    from src.config import Settings
    from src.sync_mapping import hydrate

    org = principal.organization_id
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)

    def command(batch, case=None, key="integration050"):
        base = f"/api/v1/organizations/{org}/" + (
            f"cases/{case}" if case else f"batches/{batch}"
        )
        ready = client.get(base + "/analysis-readiness").json()
        data = dict(
            ready["configuration"],
            expected_context_generation=ready["expected_context_generation"],
        )
        if case:
            data["expected_case_version"] = ready["expected_case_version"]
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                ),
                dict(org=str(org), uid=str(principal.user_id)),
            )
            return submit(
                c,
                principal,
                batch,
                case,
                key,
                Command.model_validate(data),
                Settings(_env_file=None),
            )

    try:
        batch, doc = fixture(2)
        command(batch)
        with cluster.admin() as c:
            cases = [
                x[0]
                for x in c.execute(
                    "SELECT id FROM app.cases WHERE batch_id=%s ORDER BY id", (batch,)
                )
            ]
            original = c.execute(
                "SELECT composition::text FROM app.batch_snapshots WHERE batch_id=%s",
                (batch,),
            ).fetchone()[0]
            if reject_peer is not None:
                decision = reject_peer(cases[1], cases[0])
            else:
                decision = uuid4()
                c.execute(
                    "INSERT INTO app.case_decisions(id,organization_id,case_id,actor_id,kind,authority_basis,rationale,expected_version,idempotency_key,payload_fingerprint) SELECT %s,organization_id,id,%s,'reject','owner review','Synthetic duplicate rejection',version,'reject050',repeat('a',64) FROM app.cases WHERE id=%s",
                    (decision, principal.user_id, cases[1]),
                )
                c.execute(
                    "UPDATE app.cases SET rejected_at=clock_timestamp(),version=version+1 WHERE id=%s",
                    (cases[1],),
                )
                c.execute(
                    "UPDATE app.batches SET context_generation=context_generation+1 WHERE id=%s",
                    (batch,),
                )
        command(batch, cases[0], "rerun050")
        with cluster.admin() as c:
            contexts = c.execute(
                "SELECT composition FROM app.batch_snapshots WHERE batch_id=%s ORDER BY context_version",
                (batch,),
            ).fetchall()
            rejected = next(m for m in contexts[-1][0]["registry"] if m["rejected_at"])
            assert rejected["rejection"]["disposition_id"] == str(decision)
            assert rejected["rejection"]["authority_basis"] == "owner review"
            assert (
                c.execute(
                    "SELECT composition::text FROM app.batch_snapshots WHERE batch_id=%s ORDER BY context_version LIMIT 1",
                    (batch,),
                ).fetchone()[0]
                == original
            )
            try:
                c.execute(
                    "SELECT app.freeze_registry_rejections(%s,%s::jsonb)",
                    (
                        org,
                        json.dumps(
                            [
                                dict(
                                    case_id=str(uuid4()),
                                    rejected_at=rejected["rejected_at"],
                                )
                            ]
                        ),
                    ),
                )
            except Exception as exc:
                assert getattr(exc, "sqlstate", None) == "22023"
            else:
                raise AssertionError("missing authority accepted")
            request = c.execute(
                "SELECT active_request_id FROM app.cases WHERE id=%s", (cases[0],)
            ).fetchone()[0]
            c.execute(
                "INSERT INTO app.sync_jobs(request_id,organization_id) SELECT id,organization_id FROM app.analysis_requests WHERE id=%s ON CONFLICT DO NOTHING",
                (request,),
            )
            token = uuid4()
            c.execute(
                "UPDATE app.sync_jobs SET generation=1,lease_token=%s,lease_expires_at=clock_timestamp()+interval '60 seconds',state='running' WHERE request_id=%s",
                (token, request),
            )
            source = c.execute(
                "SELECT app.sync_sources(%s,%s,1)", (request, token)
            ).fetchone()[0]
        with tempfile.TemporaryDirectory() as folder:
            folder = str(Path(folder).resolve())
            for d in source["documents"]:
                p = Path(folder) / d["storage_key"]
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(source_bytes[d["content_hash"]])
            envelope = hydrate(source, folder).model_dump(mode="json")
            envelope.update(
                transport_version="durable-business-v2",
                mapping_version="application-source-v2",
            )
            connected(
                cluster,
                client,
                principal,
                root=Path(folder),
                request=request,
                case=cases[0],
                envelope=envelope,
                publish=command,
                batch=batch,
            )
        print(
            "PASS actual 038 initial/rerun rejection authority, immutable history, missing-authority denial and real 039 hydration",
            flush=True,
        )
    finally:
        engine.dispose()


def connected(
    cluster, client, principal, *, root, request, case, envelope, publish, batch
):
    import asyncio
    import os
    import signal
    import socket
    import subprocess
    import time

    import httpx
    from src.business_policy import outcome
    from src.contracts.business_v2 import BusinessSubmissionV2
    from src.sync_store import SyncStore
    from src.sync_worker import SyncWorker

    runtime = root / "workflow.json"
    runtime.write_text(
        json.dumps(
            dict(
                host=cluster.target.host,
                port=cluster.target.port,
                database=cluster.target.database,
                capability="workflow",
                **cluster.target.credentials["workflow"],
            )
        )
    )
    runtime.chmod(0o600)
    secret = root / "service-secret"
    secret.write_text("d" * 64)
    secret.chmod(0o600)
    sync_profile = root / "sync.json"
    sync_profile.write_text(
        json.dumps(
            dict(
                host=cluster.target.host,
                port=cluster.target.port,
                database=cluster.target.database,
                capability="sync",
                **cluster.target.credentials["sync"],
            )
        )
    )
    sync_profile.chmod(0o600)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    env = {
        k: v
        for k, v in os.environ.items()
        if k in {"PATH", "LANG", "LC_ALL", "SYSTEMROOT"}
    }
    env.update(
        SYNCRAI_WORKFLOW_DURABLE_ENABLED="true",
        SYNCRAI_WORKFLOW_BUSINESS_ENABLED="true",
        SYNCRAI_WORKFLOW_DATABASE_FILE=str(runtime),
        SYNCRAI_WORKFLOW_SERVICE_SECRET_FILE=str(secret),
    )
    python = str(ROOT / "agentic-workflow/.venv/bin/python")
    processes = []
    with tempfile.TemporaryFile() as log:
        try:
            for args in [
                [
                    "-m",
                    "uvicorn",
                    "application:application",
                    "--host",
                    "127.0.0.1",
                    "--port",
                    str(port),
                ],
                ["-m", "src.durable_worker"],
            ]:
                processes.append(
                    subprocess.Popen(
                        [python, *args],
                        cwd=ROOT / "agentic-workflow",
                        env=env,
                        stdout=log,
                        stderr=log,
                        start_new_session=True,
                    )
                )
            url = "http://127.0.0.1:" + str(port)
            deadline = time.monotonic() + 30
            while time.monotonic() < deadline:
                try:
                    r = httpx.get(
                        url + "/internal/v1/business-capability",
                        headers={"Authorization": "Bearer " + "d" * 64},
                        trust_env=False,
                    )
                    if r.status_code == 200 and r.json()["available"]:
                        break
                except httpx.HTTPError:
                    pass
                time.sleep(0.1)
            else:
                raise AssertionError("real business worker did not become available")
            with cluster.admin() as c:
                c.execute(
                    "INSERT INTO app.sync_jobs(request_id,organization_id) SELECT id,organization_id FROM app.analysis_requests ON CONFLICT DO NOTHING"
                )
                c.execute(
                    "UPDATE app.sync_jobs SET next_attempt_at=clock_timestamp()+interval '1 day' WHERE request_id<>%s",
                    (request,),
                )
                c.execute(
                    "UPDATE app.sync_jobs SET state='pending',lease_token=NULL,lease_expires_at=NULL,next_attempt_at=clock_timestamp() WHERE request_id=%s",
                    (request,),
                )
            store = SyncStore(sync_profile)
            original_call = store.call
            errors = []

            def observed_call(function, **params):
                try:
                    return original_call(function, **params)
                except Exception as exc:
                    origin = getattr(exc, "orig", None) or getattr(
                        exc, "__cause__", None
                    )
                    diag = getattr(origin, "diag", None)
                    errors.append(getattr(diag, "message_primary", type(exc).__name__))
                    print(
                        "050 database helper",
                        function,
                        getattr(diag, "message_primary", type(exc).__name__),
                        flush=True,
                    )
                    raise

            store.call = observed_call

            async def execute():
                async with httpx.AsyncClient(
                    base_url=url,
                    headers={"Authorization": "Bearer " + "d" * 64},
                    trust_env=False,
                    timeout=httpx.Timeout(20, connect=5),
                ) as http:
                    worker = SyncWorker(store, http, str(root), heartbeat_seconds=0.2)
                    task = asyncio.create_task(worker.run())
                    try:
                        deadline = time.monotonic() + 60
                        while time.monotonic() < deadline:
                            if errors:
                                raise AssertionError(errors)
                            with cluster.admin() as c:
                                row = c.execute(
                                    "SELECT state,last_error FROM app.business_promotions WHERE request_id=%s",
                                    (request,),
                                ).fetchone()
                            if row and row[0] in {"accepted", "historical", "invalid"}:
                                assert row[0] == "accepted", row
                                break
                            await asyncio.sleep(0.2)
                        else:
                            raise AssertionError(
                                "real connected result did not promote"
                            )
                    finally:
                        worker.stopping.set()
                        await asyncio.wait_for(task, 10)

            try:
                asyncio.run(execute())
            finally:
                store.close()
            with cluster.admin() as c:
                payload = c.execute(
                    "SELECT payload FROM app.sync_results WHERE request_id=%s",
                    (request,),
                ).fetchone()[0]
                env = c.execute(
                    "SELECT payload FROM app.sync_envelopes WHERE request_id=%s",
                    (request,),
                ).fetchone()[0]
                expected = outcome(
                    payload, BusinessSubmissionV2.model_validate_json(json.dumps(env))
                )
                row = c.execute(
                    "SELECT last_accepted_outcome,accepted_is_stale,processing FROM app.cases WHERE id=%s",
                    (case,),
                ).fetchone()
                assert row == (expected, False, "completed"), row
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.check_results x JOIN app.analysis_results r ON r.id=x.result_id WHERE r.request_id=%s",
                        (request,),
                    ).fetchone()[0]
                    > 0
                )
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.field_provenance WHERE check_result_id IN(SELECT id FROM app.check_results WHERE result_id=(SELECT id FROM app.analysis_results WHERE request_id=%s))",
                        (request,),
                    ).fetchone()[0]
                    > 0
                )
            with cluster.admin() as c:
                association = c.execute(
                    "SELECT submission_id FROM app.analysis_submission_requests WHERE request_id=%s",
                    (request,),
                ).fetchone()[0]
                assert (
                    c.execute(
                        "SELECT count(*) FROM workflow.stage_snapshots WHERE job_id=(SELECT workflow_job_id FROM app.sync_jobs WHERE request_id=%s)",
                        (request,),
                    ).fetchone()[0]
                    > 0
                )
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.stage_projections WHERE request_id=%s",
                        (request,),
                    ).fetchone()[0]
                    == 1
                )
            progress_path = f"/api/v1/organizations/{principal.organization_id}/batches/{batch}/analysis-submissions/{association}/progress"
            progress = client.get(progress_path)
            assert progress.status_code == 200, progress.text
            assert progress.json()["processing"] == "completed", progress.json()
            assert progress.json()["execution"]["accepted"] == 1
            assert progress.json()["stages"][-1]["state"] == "completed"
            print(
                "PASS real worker stage snapshots through authenticated HTTP, sync projection and accepted-outcome progress",
                flush=True,
            )
            detail = client.get(
                f"/api/v1/organizations/{principal.organization_id}/cases/{case}"
            )
            assert detail.status_code == 200, detail.text
            assert detail.json()["checks"]["items"], detail.json()
            from database.verify_summary import connected_summary

            connected_summary(client, principal.organization_id, batch)
            base = f"/api/v1/organizations/{principal.organization_id}/cases/{case}"
            explained = client.get(base + "/explanation?limit=1")
            assert explained.status_code == 200, explained.text
            page = explained.json()
            assert len(page["items"]) == 1 and page["next_url"]
            assert client.get(page["next_url"]).status_code == 200
            fragment = client.get(page["items"][0]["sentence_url"])
            assert fragment.status_code == 200 and fragment.json()["text"]
            assert client.get(base + "/explanation?cursor=invalid").status_code == 409
            assert client.get(
                f"/api/v1/organizations/{uuid4()}/cases/{case}/explanation"
            ).status_code in {403, 404}
            promotion_races(
                cluster,
                client,
                principal,
                root=root,
                url=url,
                profile=sync_profile,
                publish=publish,
                batch=batch,
                case=case,
            )
            print(
                "PASS actual HTTP durable 046–049 execution, independent sync validation, atomic outcome and normalized case/provenance reads",
                flush=True,
            )
        except Exception:
            log.seek(0)
            # Service logs contain only sanitized errors and synthetic route metadata.
            print(log.read().decode()[-5000:], flush=True)
            raise
        finally:
            for process in processes:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGTERM)
                    try:
                        process.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        os.killpg(process.pid, signal.SIGKILL)
                        process.wait()


def promotion_races(
    cluster, client, principal, *, root, url, profile, publish, batch, case
):
    import asyncio
    import time
    from concurrent.futures import ThreadPoolExecutor

    import httpx
    from src.sync_store import SyncStore
    from src.sync_worker import SyncWorker

    org = principal.organization_id

    def state():
        with cluster.admin() as c:
            return c.execute(
                "SELECT accepted_result_id,last_accepted_outcome,accepted_is_stale,version,processing FROM app.cases WHERE id=%s",
                (case,),
            ).fetchone()

    async def deliver(request):
        store = SyncStore(profile)
        try:
            with cluster.admin() as c:
                c.execute(
                    "INSERT INTO app.sync_jobs(request_id,organization_id) SELECT id,organization_id FROM app.analysis_requests ON CONFLICT DO NOTHING"
                )
                c.execute(
                    "UPDATE app.sync_jobs SET next_attempt_at=clock_timestamp()+interval '1 day' WHERE request_id<>%s",
                    (request,),
                )
                c.execute(
                    "UPDATE app.sync_jobs SET next_attempt_at=clock_timestamp() WHERE request_id=%s",
                    (request,),
                )
            async with httpx.AsyncClient(
                base_url=url,
                headers={"Authorization": "Bearer " + "d" * 64},
                trust_env=False,
                timeout=20,
            ) as http:
                worker = SyncWorker(store, http, str(root), heartbeat_seconds=0.2)
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    job = await asyncio.to_thread(store.claim)
                    if job:
                        assert job["request_id"] == str(request)
                        await worker.execute(job)
                    with cluster.admin() as c:
                        if c.execute(
                            "SELECT 1 FROM app.sync_results WHERE request_id=%s",
                            (request,),
                        ).fetchone():
                            break
                    await asyncio.sleep(0.2)
                else:
                    with cluster.admin() as c:
                        diagnostic = c.execute(
                            "SELECT j.state,j.last_error,w.state,w.terminal_error,s.stages FROM app.sync_jobs j LEFT JOIN workflow.jobs w ON w.id=j.workflow_job_id LEFT JOIN workflow.stage_snapshots s ON s.job_id=w.id AND s.generation=w.lease_generation WHERE j.request_id=%s",
                            (request,),
                        ).fetchone()
                    raise AssertionError(
                        "delivery did not reach stored result: " + str(diagnostic)
                    )
        finally:
            store.close()

    def pending(label):
        publish(batch, case, "race050-" + label)
        with cluster.admin() as c:
            request = c.execute(
                "SELECT active_request_id FROM app.cases WHERE id=%s", (case,)
            ).fetchone()[0]
        asyncio.run(deliver(request))
        store = SyncStore(profile)
        with ThreadPoolExecutor(2) as pool:
            claims = list(pool.map(lambda _: store.call("business_claim"), range(2)))
        claims = [c for c in claims if c]
        assert len(claims) == 1 and claims[0]["request_id"] == str(request)
        return store, claims[0]

    def accept(store, job):
        return store.owned("business_promote", job, fingerprint=job["fingerprint"])

    def count(request):
        with cluster.admin() as c:
            return c.execute(
                "SELECT count(*) FROM app.case_events WHERE request_id=%s AND event_type='analysis_accepted'",
                (request,),
            ).fetchone()[0]

    store, job = pending("concurrent")
    try:
        before = state()
        with ThreadPoolExecutor(2) as pool:
            accepted = list(pool.map(lambda _: accept(store, job), range(2)))
        assert accepted[0] == accepted[1] and accepted[0]["disposition"] == "accepted"
        assert state()[3] == before[3] + 1 and count(job["request_id"]) == 1
        assert accept(store, job) == accepted[0]
    finally:
        store.close()
    store, job = pending("lease")
    try:
        before = state()
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.business_promotions SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE request_id=%s",
                (job["request_id"],),
            )
        assert accept(store, job) is None and state() == before
        recovered = store.call("business_claim")
        assert recovered and recovered["generation"] > job["generation"]
        assert accept(store, job) is None
        assert accept(store, recovered)["disposition"] == "accepted"
    finally:
        store.close()
    store, job = pending("lock-expiry")
    try:
        before = state()
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.business_promotions SET lease_expires_at=clock_timestamp()+interval '250 milliseconds' WHERE request_id=%s",
                (job["request_id"],),
            )
            c.execute("BEGIN")
            c.execute("SELECT id FROM app.batches WHERE id=%s FOR UPDATE", (batch,))
            with ThreadPoolExecutor(1) as pool:
                waiting = pool.submit(accept, store, job)
                time.sleep(0.5)
                c.execute("COMMIT")
                assert waiting.result() is None
        assert state() == before
        recovered = store.call("business_claim")
        assert accept(store, recovered)["disposition"] == "accepted"
    finally:
        store.close()
    store, job = pending("invalid")
    try:
        before = state()
        job["payload"]["checks"] = []
        asyncio.run(SyncWorker(store, None, str(root)).promote(job))
        after = state()
        assert after[:3] == before[:3] and after[4] == "failed"
        assert count(job["request_id"]) == 0
    finally:
        store.close()
    store, job = pending("policy")
    try:
        before = state()
        alternative = uuid4()
        with cluster.admin() as c:
            selected = c.execute(
                "SELECT rule_set_id FROM app.analysis_selections WHERE organization_id=%s",
                (org,),
            ).fetchone()[0]
            c.execute(
                "INSERT INTO app.rule_sets(id,organization_id,business_pack_id,pack_version,rule_version,definition) VALUES(%s,%s,'procure_to_pay','fixture-v0.1','synthetic-policy-switch','{}')",
                (alternative, org),
            )
            c.execute(
                "INSERT INTO app.analysis_configurations SELECT organization_id,%s,schema_version,evaluator_version,definition_fingerprint FROM app.analysis_configurations WHERE organization_id=%s AND rule_set_id=%s",
                (alternative, org, selected),
            )
            c.execute(
                "UPDATE app.analysis_selections SET rule_set_id=%s WHERE organization_id=%s",
                (alternative, org),
            )
        assert (
            accept(store, job)["disposition"] == "historical"
            and state()[:3] == before[:3]
        )
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.analysis_selections SET rule_set_id=%s WHERE organization_id=%s",
                (selected, org),
            )
    finally:
        store.close()
    store, job = pending("security")
    try:
        before = state()
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                (org,),
            )
        assert (
            accept(store, job)["disposition"] == "historical"
            and state()[:3] == before[:3]
        )
        response = client.get(f"/api/v1/organizations/{org}/cases/{case}")
        assert (
            response.status_code == 200
            and response.json()["state"]["current_outcome"] is None
            and not response.json()["state"]["can_close"]
        )
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                (org,),
            )
    finally:
        store.close()
    store, job = pending("security-serialization")
    try:

        def revoke():
            with cluster.admin() as writer:
                writer.execute(
                    "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                    (org,),
                )

        with cluster.admin() as blocker:
            blocker.execute("BEGIN")
            blocker.execute(
                "SELECT id FROM app.batches WHERE id=%s FOR UPDATE", (batch,)
            )
            with ThreadPoolExecutor(2) as pool:
                promoting = pool.submit(accept, store, job)
                deadline = time.monotonic() + 3
                observed = False
                while time.monotonic() < deadline:
                    with cluster.admin() as observer:
                        observed = bool(
                            observer.execute(
                                "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type='Lock' AND query LIKE 'SELECT app.business_promote%%'"
                            ).fetchone()[0]
                        )
                    if observed:
                        break
                    time.sleep(0.02)
                revoking = pool.submit(revoke)
                time.sleep(0.1)
                serialized = not revoking.done()
                blocker.execute("COMMIT")
                assert promoting.result()["disposition"] == "accepted"
                revoking.result()
                assert observed and serialized
        response = client.get(f"/api/v1/organizations/{org}/cases/{case}")
        assert response.json()["state"]["current_outcome"] is None
        from database.verify_summary import connected_summary

        connected_summary(client, org, batch)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                (org,),
            )
    finally:
        store.close()
    store, job = pending("policy-serialization")
    try:

        def revoke():
            with cluster.admin() as writer:
                writer.execute(
                    "UPDATE app.analysis_selections SET rule_set_id=rule_set_id WHERE organization_id=%s",
                    (org,),
                )

        with cluster.admin() as blocker:
            blocker.execute("BEGIN")
            blocker.execute(
                "SELECT id FROM app.batches WHERE id=%s FOR UPDATE", (batch,)
            )
            with ThreadPoolExecutor(2) as pool:
                promoting = pool.submit(accept, store, job)
                deadline = time.monotonic() + 3
                observed = False
                while time.monotonic() < deadline:
                    with cluster.admin() as observer:
                        observed = bool(
                            observer.execute(
                                "SELECT count(*) FROM pg_stat_activity WHERE wait_event_type='Lock' AND query LIKE 'SELECT app.business_promote%%'"
                            ).fetchone()[0]
                        )
                    if observed:
                        break
                    time.sleep(0.02)
                revoking = pool.submit(revoke)
                time.sleep(0.1)
                serialized = not revoking.done()
                blocker.execute("COMMIT")
                assert promoting.result()["disposition"] == "accepted"
                revoking.result()
                assert observed and serialized
        response = client.get(f"/api/v1/organizations/{org}/cases/{case}")
        assert response.json()["state"]["current_outcome"] is not None
        connected_summary(client, org, batch)
    finally:
        store.close()
    store, job = pending("correction")
    try:
        before = state()
        with cluster.admin() as c:
            citation = str(
                c.execute(
                    "SELECT id FROM app.field_provenance WHERE case_revision_id=(SELECT case_revision_id FROM app.analysis_requests WHERE id=%s) AND field_path='po_number' ORDER BY id LIMIT 1",
                    (job["request_id"],),
                ).fetchone()[0]
            )
        base = f"/api/v1/organizations/{org}/cases/{case}"
        ready = client.get(base + "/analysis-readiness").json()
        headers = {
            "Origin": client.app.state.settings.account_trusted_origins[0],
            "X-CSRF-Token": client.cookies.get("xs_owner_local"),
        }
        corrected = client.post(
            base + "/corrections",
            headers=headers,
            json=dict(
                expected_case_version=ready["expected_case_version"],
                idempotency_key="correction050-race",
                rationale="Synthetic correction races a stored result.",
                fields=[
                    dict(
                        field="po_number",
                        replacement_raw="PO-2",
                        citation_ids=[citation],
                    )
                ],
                links=[],
            ),
        )
        assert corrected.status_code in {200, 201}, corrected.text
        assert (
            accept(store, job)["disposition"] == "historical"
            and state()[0] == before[0]
            and state()[2]
        )
    finally:
        store.close()
    store, job = pending("corrected-rerun")
    try:
        assert accept(store, job)["disposition"] == "accepted"
        with cluster.admin() as c:
            payload = c.execute(
                "SELECT payload FROM app.sync_results WHERE request_id=%s",
                (job["request_id"],),
            ).fetchone()[0]
        assert any(n["kind"] == "correction" for n in payload["provenance"])
    finally:
        store.close()
    store, job = pending("rejection")
    try:
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO app.case_decisions(id,organization_id,case_id,actor_id,kind,authority_basis,rationale,expected_version,idempotency_key,payload_fingerprint) SELECT %s,organization_id,id,%s,'reject','owner review','Synthetic rejection races promotion',version,'reject050-final',repeat('a',64) FROM app.cases WHERE id=%s",
                (uuid4(), principal.user_id, case),
            )
            c.execute(
                "UPDATE app.cases SET rejected_at=clock_timestamp(),version=version+1 WHERE id=%s",
                (case,),
            )
            c.execute(
                "UPDATE app.batches SET context_generation=context_generation+1 WHERE id=%s",
                (batch,),
            )
        assert accept(store, job)["disposition"] == "historical"
        response = client.get(f"/api/v1/organizations/{org}/cases/{case}")
        assert response.status_code == 200 and response.json()["status"] == "rejected"
    finally:
        store.close()
    print(
        "PASS stored-result recovery, concurrent/idempotent promotion, lost/expired ownership, unchanged failure retention, policy/security/correction/rejection fences and real corrected rerun",
        flush=True,
    )


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url())
        run(cluster, sync_check=probe)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
