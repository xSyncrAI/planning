"""074 acceptance in a harness-owned database; no external reset target or paid calls."""

# SQL remains intact for review.
# ruff: noqa: E501

import json
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import psycopg
from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import initialize, migrate
from database.verify_analysis_requests import run


def workflow_fences(cluster):
    job, request, org, case, token = [uuid4() for _ in range(5)]
    with cluster.admin() as c:
        c.execute(
            "INSERT INTO workflow.jobs(id,request_id,organization_id,case_id,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,state,lease_token,lease_generation,lease_expires_at,attempt_count) VALUES(%s,%s,%s,%s,%s::jsonb,%s,'durable-business-v2','procure_to_pay','v1','running',%s,1,clock_timestamp()+interval '60 seconds',1)",
            (
                job,
                request,
                org,
                case,
                json.dumps(dict(transport_version="durable-business-v2")),
                "0" * 64,
                token,
            ),
        )
    engine = create_engine(cluster.target.url("workflow"), hide_parameters=True)
    stages = json.dumps(
        [
            dict(
                stage="matching",
                state="running",
                unit="member_work",
                total=2,
                completed=0,
                running=1,
                failed=0,
                queued=1,
            )
        ]
    )

    def record(seq=1, lease=token):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_workflow")
            return c.scalar(
                text("SELECT workflow.record_progress(:j,:t,1,:s,CAST(:p AS jsonb))"),
                dict(j=job, t=lease, s=seq, p=stages),
            )

    try:
        assert record() and record() and not record(2, uuid4())
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT sequence FROM workflow.stage_snapshots WHERE job_id=%s",
                    (job,),
                ).fetchone()[0]
                == 1
            )
        with ThreadPoolExecutor(1) as pool:
            with cluster.admin() as lock:
                with lock.transaction():
                    lock.execute(
                        "SELECT id FROM workflow.jobs WHERE id=%s FOR UPDATE", (job,)
                    )
                    future = pool.submit(record, 2)
                    lock.execute(
                        "UPDATE workflow.jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE id=%s",
                        (job,),
                    )
            assert future.result(timeout=10) is False
        assert not record(3)
        migrate(cluster.target, "workflow")
        print(
            "PASS workflow current-role grants, duplicate sequencing, lock-wait expiry and repeat migration"
        )
    finally:
        engine.dispose()


def application(cluster, client, principal, fixture, source_bytes):
    from src.analysis_models import Command
    from src.analysis_requests import submit
    from src.config import Settings
    from src.contracts.progress import Observation

    batch, _ = fixture(2)
    org = principal.organization_id
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)
    base = f"/api/v1/organizations/{org}"
    ready = client.get(base + f"/batches/{batch}/analysis-readiness").json()
    with engine.begin() as c:
        c.exec_driver_sql("SET LOCAL ROLE xs_app")
        c.execute(
            text(
                "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
            ),
            dict(org=str(org), uid=str(principal.user_id)),
        )
        receipt = submit(
            c,
            principal,
            batch,
            None,
            "progress074",
            Command(
                **ready["configuration"],
                expected_context_generation=ready["expected_context_generation"],
            ),
            Settings(_env_file=None),
        )
    path = base + f"/batches/{batch}/analysis-submissions/{receipt['id']}/progress"
    v2 = client.get(path + "/v2")
    assert v2.status_code == 200, v2.text
    assert v2.json()["progress_version"] == "batch-progress-v2"
    assert all("blocked" in stage for stage in v2.json()["stages"])
    accepted = client.get(path + "/outcomes")
    assert accepted.status_code == 200, accepted.text
    assert accepted.json()["total"] == 2 and accepted.json()["accepted"] == 0
    assert accepted.json()["basis"] == "recorded_run_acceptance"
    foreign = path.replace(str(org), str(uuid4()))
    assert client.get(foreign + "/v2").status_code in {403, 404}
    assert client.get(foreign + "/outcomes").status_code in {403, 404}

    response = client.get(path)
    assert response.status_code == 200, response.text
    p = response.json()
    assert (
        p["files"]["included"] == 1
        and p["execution"]["total"] == 2
        and p["processing"] == "queued"
    )
    with cluster.admin() as c:
        req = c.execute(
            "SELECT r.id,r.case_id FROM app.analysis_requests r JOIN app.analysis_submission_requests m ON m.request_id=r.id WHERE m.submission_id=%s ORDER BY r.id",
            (receipt["id"],),
        ).fetchone()
        token, job = uuid4(), uuid4()
        c.execute(
            "INSERT INTO app.sync_jobs(request_id,organization_id,state,workflow_job_id,generation,lease_token,lease_expires_at) VALUES(%s,%s,'running',%s,1,%s,clock_timestamp()+interval '60 seconds')",
            (req[0], org, job, token),
        )
        c.execute(
            "INSERT INTO app.sync_envelopes VALUES(%s,%s,'{}',%s)",
            (req[0], org, "0" * 64),
        )
    from datetime import datetime, timezone

    value = Observation(
        request_id=req[0],
        job_id=job,
        organization_id=org,
        case_id=req[1],
        envelope_fingerprint="0" * 64,
        attempt_generation=1,
        sequence=2,
        last_progress_at=datetime.now(timezone.utc),
        stages=[
            dict(
                stage="extraction",
                state="completed",
                unit="member_work",
                total=2,
                completed=2,
                running=0,
                failed=0,
                queued=0,
            ),
            dict(
                stage="matching",
                state="running",
                unit="member_work",
                total=2,
                completed=1,
                running=1,
                failed=0,
                queued=0,
            ),
        ],
    )
    sync = create_engine(cluster.target.url("sync"), hide_parameters=True)
    try:

        def record(v):
            with sync.begin() as c:
                c.exec_driver_sql("SET LOCAL ROLE xs_sync")
                return c.scalar(
                    text("SELECT app.sync_progress(:r,:t,1,CAST(:p AS jsonb))"),
                    dict(r=req[0], t=token, p=v.model_dump_json()),
                )

        assert record(value) and record(value.model_copy(update=dict(sequence=1)))
        p = client.get(path).json()
        assert p["active_stage"] == "extraction", p
        assert p["files"]["included"] == 1 and p["stages"][2]["running"] == 1
        requests = client.get(path + "/requests?limit=1").json()
        assert len(requests["items"]) == 1 and requests["next_cursor"]
        discovered = client.get(base + "/analysis-progress?limit=20")
        assert discovered.status_code == 200 and any(
            x["submission_id"] == receipt["id"] for x in discovered.json()["items"]
        )
        foreign = client.get(path.replace(str(org), str(uuid4())))
        assert foreign.status_code in {403, 404}
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT sequence FROM app.stage_projections WHERE request_id=%s",
                    (req[0],),
                ).fetchone()[0]
                == 2
            )
            for statement, expected in [
                (
                    "UPDATE app.stage_projections SET generation=4 WHERE request_id=%s",
                    "23514",
                ),
                (
                    "UPDATE app.stage_projections SET csv=true WHERE request_id=%s",
                    "22023",
                ),
            ]:
                try:
                    with c.transaction():
                        c.execute(statement, (req[0],))
                    raise AssertionError("legacy progress boundary was weakened")
                except psycopg.Error as denied:
                    assert denied.sqlstate == expected
            c.execute(
                "UPDATE app.sync_jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE request_id=%s",
                (req[0],),
            )
        assert not record(value.model_copy(update=dict(sequence=3)))
        print(
            "PASS application authorized progress/discovery, one-file/two-request cohorts, pagination, out-of-order projection, expired sync authority"
        )
        large, _ = fixture(1000)
        ready = client.get(base + f"/batches/{large}/analysis-readiness").json()
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                ),
                dict(org=str(org), uid=str(principal.user_id)),
            )
            # Build a read-capacity fixture using the same publication helper.
            # This longer setup budget is NOT the production Start analysis budget.
            c.exec_driver_sql("SET LOCAL statement_timeout='120s'")
            settings = Settings(_env_file=None)
            receipt = c.scalar(
                text(
                    "SELECT app.submit_owner_analysis(:org,:batch,NULL,:key,CAST(:cmd AS jsonb),CAST(:caps AS jsonb))"
                ),
                dict(
                    org=org,
                    batch=large,
                    key="progress074-large",
                    cmd=Command(
                        **ready["configuration"],
                        expected_context_generation=ready[
                            "expected_context_generation"
                        ],
                    ).model_dump_json(),
                    caps=json.dumps(
                        dict(
                            cases=settings.analysis_max_cases,
                            lines=settings.analysis_max_lines,
                            snapshot_bytes=settings.analysis_max_snapshot_bytes,
                            request_bytes=settings.analysis_max_request_bytes,
                        )
                    ),
                ),
            )
            # Default publication bounds correctly reject this unusually large
            # provenance context. Verify rollback, then prepare only a metadata
            # inspection fixture with a harness-only larger snapshot allowance.
            assert receipt == {"error": "analysis_capacity_exceeded"}, receipt
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM app.analysis_submissions WHERE batch_id=:batch"
                    ),
                    dict(batch=large),
                )
                == 0
            )
            receipt = c.scalar(
                text(
                    "SELECT app.submit_owner_analysis(:org,:batch,NULL,:key,CAST(:cmd AS jsonb),CAST(:caps AS jsonb))"
                ),
                dict(
                    org=org,
                    batch=large,
                    key="progress074-metadata-only",
                    cmd=Command(
                        **ready["configuration"],
                        expected_context_generation=ready[
                            "expected_context_generation"
                        ],
                    ).model_dump_json(),
                    caps=json.dumps(
                        dict(
                            cases=1000,
                            lines=10000,
                            snapshot_bytes=128 * 1024 * 1024,
                            request_bytes=settings.analysis_max_request_bytes,
                        )
                    ),
                ),
            )
            assert "error" not in receipt, receipt
        largepath = (
            base + f"/batches/{large}/analysis-submissions/{receipt['id']}/progress"
        )
        response = client.get(largepath)
        assert response.status_code == 200, response.text
        assert (
            response.json()["execution"]["total"] == 1000
            and response.json()["files"]["included"] == 1
        )
        seen = set()
        cursor = None
        for _ in range(10):
            response = client.get(
                largepath + "/requests",
                params={"limit": 100, **({"cursor": cursor} if cursor else {})},
            )
            assert response.status_code == 200, response.text
            page = response.json()
            assert len(page["items"]) == 100
            for item in page["items"]:
                assert item["request_id"] not in seen
                seen.add(item["request_id"])
            cursor = page["next_cursor"]
        assert len(seen) == 1000 and cursor is None
        print(
            "PASS 1000-request persisted metadata cohort, ten bounded pages and one unique source file; harness-only setup allowance; production capacity denial remains unchanged",
            flush=True,
        )
        with sync.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_sync")
            legacy_job = c.scalar(text("SELECT app.sync_claim()"))
        assert legacy_job is not None
        window = datetime.fromisoformat(
            legacy_job["deadline"]
        ) - datetime.fromisoformat(legacy_job["started_at"])
        assert 1799 <= window.total_seconds() < 1801
        print(
            "PASS legacy progress generation/lane guards and 30-minute observation window",
            flush=True,
        )

        accepted_outcome_fixture(cluster, client, principal, fixture)

    finally:
        engine.dispose()
        sync.dispose()


def accepted_outcome_fixture(cluster, client, principal, fixture):
    """Test-only seeded acceptance witnesses, not workflow execution evidence."""
    batch, _ = fixture(6)
    org = principal.organization_id
    base = f"/api/v1/organizations/{org}/batches/{batch}"
    ready = client.get(base + "/analysis-readiness").json()
    command = ready["configuration"] | dict(
        expected_context_generation=ready["expected_context_generation"]
    )
    # Existing helper submits through the actual authorized service transaction.
    from src.analysis_models import Command
    from src.analysis_requests import submit
    from src.config import Settings

    engine = create_engine(cluster.target.url("app"), hide_parameters=True)
    try:
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                ),
                dict(org=str(org), uid=str(principal.user_id)),
            )
            receipt = submit(
                c,
                principal,
                batch,
                None,
                "progress078-outcomes",
                Command(**command),
                Settings(_env_file=None),
            )
        path = base + f"/analysis-submissions/{receipt['id']}/progress/outcomes"
        with cluster.admin() as c:
            rows = c.execute(
                "SELECT r.id,r.case_id FROM app.analysis_requests r JOIN app.analysis_submission_requests m ON m.organization_id=r.organization_id AND m.request_id=r.id WHERE m.submission_id=%s ORDER BY r.id",
                (receipt["id"],),
            ).fetchall()
            for i, (request, case) in enumerate(rows):
                disposition = (
                    "accepted" if i < 4 else "historical" if i == 4 else "invalid"
                )
                result, event = uuid4(), uuid4()
                c.execute(
                    "INSERT INTO app.sync_jobs(request_id,organization_id,state,disposition) VALUES(%s,%s,'completed',%s)",
                    (request, org, disposition),
                )
                c.execute(
                    "INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition) VALUES(%s,%s,%s,%s,'{}',%s,%s)",
                    (result, org, case, request, "0" * 64, disposition),
                )
                if i < 3:
                    outcome = ["auto_cleared", "awaiting_review", "human_resolved"][i]
                    c.execute(
                        "INSERT INTO app.case_events(id,organization_id,case_id,request_id,event_type,metadata) VALUES(%s,%s,%s,%s,'synthetic_acceptance_witness','{}')",
                        (event, org, case, request),
                    )
                    c.execute(
                        "INSERT INTO app.run_acceptances VALUES(%s,%s,%s,%s,%s,clock_timestamp(),%s,'application-clearance-v1','decision-scope-v1',true)",
                        (org, case, request, result, event, outcome),
                    )
        first = client.get(path)
        assert first.status_code == 200, first.text
        counts = first.json()
        assert [
            counts[k]
            for k in [
                "total",
                "accepted",
                "auto_cleared",
                "review_required",
                "human_resolved",
                "unavailable",
                "historical",
                "invalid",
            ]
        ] == [6, 4, 1, 1, 1, 1, 1, 1], counts
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.cases SET active_request_id=NULL,last_accepted_outcome='human_resolved' WHERE organization_id=%s AND batch_id=%s",
                (org, batch),
            )
        later = client.get(path).json()
        assert later["superseded"] == 6
        assert all(
            later[k] == counts[k]
            for k in [
                "accepted",
                "auto_cleared",
                "review_required",
                "human_resolved",
                "unavailable",
            ]
        )
        assert client.get(path.replace(str(org), str(uuid4()))).status_code in {
            403,
            404,
        }
        assert client.get(path.replace(receipt["id"], str(uuid4()))).status_code == 404
        print(
            "PASS 078 immutable accepted-run categories, unknown coverage, historical/invalid, superseded stability and foreign submission denial (seeded witnesses)",
            flush=True,
        )
    finally:
        engine.dispose()


def main():
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--outcomes-only", action="store_true")
    args = parser.parse_args()
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url())
        if args.outcomes_only:
            run(
                cluster,
                sync_check=lambda cl, client, principal, fixture, source: (
                    accepted_outcome_fixture(cl, client, principal, fixture)
                ),
            )
        else:
            workflow_fences(cluster)
            run(cluster, sync_check=application)
        print(
            "PASS 074 disposable migration and API verification; zero paid provider calls"
        )
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
