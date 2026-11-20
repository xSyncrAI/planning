"""042 acceptance on harness-owned disposable PostgreSQL; no held-out inputs."""

# Keep verification SQL readable.
# ruff: noqa: E501

import json
import secrets
import sys
import tempfile
import time
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_cases import accepted, fixtures
from database.verify_validation import seed


def run(cluster):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from fastapi.testclient import TestClient
    from src.accounts import digest
    from src.apis import create_app
    from src.config import Settings
    from src.summary import METRICS, projection

    org, doc = seed(cluster)
    foreign, foreign_doc = seed(cluster)
    values = [
        ("10.01", "USD"),
        ("-2.00", "USD"),
        ("9.12", "EUR"),
        (None, "EUR"),
        ("5.00", None),
        (None, None),
        ("0.01", "USD"),
        ("1", "USD"),
        ("1", "USD"),
    ]
    kinds = [
        "price",
        "receipt_coverage",
        "missing_po",
        "duplicate",
        "field_validation",
        "unsupported",
        "processing",
    ]
    fs, batch, user = fixtures(cluster, org, doc, 9, header_values=values)
    _, foreign_batch, _ = fixtures(cluster, foreign, foreign_doc, 1)
    for index, f in enumerate(fs[:7], 1):
        f["doc"] = doc
        f["result"], f["check"] = accepted(
            cluster,
            org,
            batch,
            f,
            context_version=index,
            check_type=kinds[index - 1],
            shared_failed=index != 1,
        )
    secret = secrets.token_urlsafe(32)
    empty_batch = uuid4()
    with cluster.admin() as c:
        c.execute("UPDATE app.users SET verified_at=now() WHERE id=%s", (user,))
        c.execute(
            "INSERT INTO app.user_credentials(id,user_id,kind,password_hash,version) VALUES(%s,%s,'password','synthetic',1)",
            (uuid4(), user),
        )
        c.execute(
            "INSERT INTO app.owner_sessions(id,user_id,secret_digest,proof_digest,credential_version,expires_at) VALUES(%s,%s,%s,%s,1,now()+interval '1 hour')",
            (uuid4(), user, digest(secret), digest(secret)),
        )
        c.execute(
            "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'owner')",
            (uuid4(), org, user),
        )
        c.execute(
            "INSERT INTO app.batches(id,organization_id,created_by,name) VALUES(%s,%s,%s,'Empty synthetic batch')",
            (empty_batch, org, user),
        )
        # A second price observation must not double the category's case count.
        f = fs[0]
        c.execute(
            "INSERT INTO app.check_results(id,organization_id,case_id,result_id,line_id,check_type,execution_state,result,subject_key) VALUES(%s,%s,%s,%s,%s,'price','completed','fail','second-observation')",
            (uuid4(), org, f["case"], f["result"], f["line"]),
        )
        # One actual shared quantity observation with two participants.
        shared, analysis = c.execute(
            "SELECT x.id,x.snapshot_analysis_id FROM app.po_line_check_results x JOIN app.analysis_requests r ON r.snapshot_analysis_id=x.snapshot_analysis_id WHERE r.case_id=%s",
            (fs[0]["case"],),
        ).fetchone()
        c.execute(
            "INSERT INTO app.check_participations(id,organization_id,shared_check_id,case_id,line_id,demand_class,quantity) VALUES(%s,%s,%s,%s,%s,'confirmed',1)",
            (uuid4(), org, shared, fs[1]["case"], fs[1]["line"]),
        )
        c.execute(
            "INSERT INTO app.business_shared_analyses SELECT %s,snapshot_analysis_id,%s FROM app.analysis_requests WHERE case_id=%s",
            (org, shared, fs[1]["case"]),
        )
        c.execute(
            "UPDATE app.cases SET processing='queued' WHERE id=%s", (fs[7]["case"],)
        )

    tables = [
        "cases",
        "case_revisions",
        "analysis_requests",
        "analysis_results",
        "case_events",
        "case_decisions",
        "check_results",
        "po_line_check_results",
        "batches",
    ]

    def fingerprints():
        with cluster.admin() as c:
            return [
                c.execute(
                    "SELECT md5(coalesce(string_agg(row_to_json(x)::text,'' ORDER BY id),'')) FROM app."
                    + t
                    + " x"
                ).fetchone()[0]
                for t in tables
            ]

    with tempfile.TemporaryDirectory(prefix="xs042-") as folder:
        profile = Path(folder) / "app.json"
        target = cluster.target
        profile.write_text(
            json.dumps(
                dict(
                    host=target.host,
                    port=target.port,
                    database=target.database,
                    capability="app",
                    **target.credentials["app"],
                )
            )
        )
        profile.chmod(0o600)
        app = create_app(
            Settings(
                _env_file=None,
                account_local_http=True,
                business_database_file=str(profile),
            )
        )
        base = f"/api/v1/organizations/{org}"
        with TestClient(app) as client:
            client.cookies.set("xs_owner_local", secret)

            def get(suffix, code=200, fixture_write=False):
                before = fingerprints()
                r = client.get(base + suffix)
                assert r.status_code == code, (suffix, r.status_code, r.text[:1000])
                assert r.headers["cache-control"] == "no-store"
                if not fixture_write:
                    assert fingerprints() == before, (
                        "GET changed persisted business state"
                    )
                assert (
                    len(r.content) <= 1024 * 1024 and "PRIVATE_SENTINEL" not in r.text
                )
                return r.json()

            def parity():
                result = get("/summary?batch_id=" + str(batch))
                items = []
                page = get("/cases?limit=2&batch_id=" + str(batch))
                while True:
                    items += page["items"]
                    if not page["next_url"]:
                        break
                    r = client.get(page["next_url"])
                    assert r.status_code == 200, r.text
                    page = r.json()
                assert result["cases"]["total"] == str(len(items))
                for status, n in result["cases"]["outcomes"].items():
                    if status == "denominator":
                        continue
                    assert int(n) == sum(x["status"] == status for x in items), (
                        status,
                        n,
                        items,
                    )
                assert all(
                    sum(
                        int(v)
                        for k, v in result["cases"][group].items()
                        if k != "denominator"
                    )
                    == len(items)
                    for group in ["outcomes", "processing", "freshness"]
                )
                for entry in result["attention"]["items"]:
                    cases = set()
                    for filt in entry["filters"]:
                        query = "&".join(
                            k + "=" + str(v) for k, v in filt.items() if v is not None
                        )
                        page = get("/cases?limit=100&" + query)
                        assert not page["next_cursor"]
                        cases.update(x["id"] for x in page["items"])
                    assert entry["count"] == str(len(cases)), entry
                return result

            for role in ["owner", "reviewer", "viewer"]:
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.memberships SET role=%s WHERE user_id=%s",
                        (role, user),
                    )
                data = parity()
                assert (
                    data["cases"]["total"] == "9"
                    and data["cases"]["outcomes"]["awaiting_review"] == "7"
                ), data
                assert data["cases"]["processing"]["queued"] == "1"
            assert get("/summary")["batches"]["total"] == "2"
            empty = get(f"/batches/{empty_batch}/summary")
            assert empty["cases"]["total"] == "0" and empty["batches"]["total"] == "1"
            selected = get(f"/batches/{batch}/summary")
            selected["scope"]["observed_at"] = data["scope"]["observed_at"]
            assert selected == data
            for route in ["summary", "evaluation"]:
                get(f"/batches/{foreign_batch}/{route}", 404)
                get(f"/batches/{uuid4()}/{route}", 404)
                get(f"/batches/{batch}/{route}?extra=1", 422)
            for query in [
                "batch_id=",
                "batch_id=no",
                "batch_id=a&batch_id=b",
                "role=evaluator",
            ]:
                get("/summary?" + query, 422)
            ev = get(f"/batches/{batch}/evaluation")
            assert ev["dataset_version"] is None and ev["evaluation_run_id"] is None
            assert {m["id"] for m in ev["metrics"]} == set(METRICS)
            assert all(
                m["value"] is None and m["denominator"] is None for m in ev["metrics"]
            )
            amount = data["amount_under_review"]
            assert (
                amount["eligible_case_count"] == "7"
                and amount["included_case_count"] == "4"
                and amount["excluded_case_count"] == "3"
            ), amount
            assert (
                amount["missing_amount_count"] == "2"
                and amount["missing_currency_count"] == "2"
            ), amount
            assert {x["currency"]: x["amount"] for x in amount["currencies"]} == {
                "USD": "8.02",
                "EUR": "9.12",
            }, amount
            counts = {x["type"]: x["count"] for x in data["attention"]["items"]}
            assert counts["price"] == "1" and counts["quantity"] == "2", counts
            assert all(int(v) > 0 for v in counts.values()), counts
            # A request-more decision changes presentation, not the review union.
            with cluster.admin() as c:
                c.execute(
                    "INSERT INTO app.case_decisions(id,organization_id,case_id,actor_id,kind,authority_basis,rationale,expected_version,idempotency_key,payload_fingerprint) SELECT %s,organization_id,id,%s,'request_more','owner review','Synthetic additional evidence request',version,'summary-request-more',repeat('a',64) FROM app.cases WHERE id=%s",
                    (uuid4(), user, fs[2]["case"]),
                )
                c.execute(
                    "INSERT INTO app.analysis_requests(id,organization_id,case_id,batch_id,case_revision_id,snapshot_analysis_id,idempotency_key,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,expected_case_version) SELECT %s,organization_id,case_id,batch_id,case_revision_id,snapshot_analysis_id,'summary-retry',input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,expected_case_version FROM app.analysis_requests WHERE case_id=%s LIMIT 1",
                    (uuid4(), fs[0]["case"]),
                )
            changed = parity()
            assert changed["cases"]["outcomes"]["awaiting_information"] == "1"
            assert (
                changed["review_required"]["count"] == "7"
                and changed["cases"]["total"] == "9"
            )
            # State precedence plus retry/freshness independence.
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.cases SET last_accepted_outcome='auto_cleared',processing='failed' WHERE id=%s",
                    (fs[0]["case"],),
                )
            data = parity()
            assert (
                data["cases"]["outcomes"]["auto_cleared"] == "1"
                and data["cases"]["processing"]["failed"] == "1"
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.cases SET accepted_is_stale=true WHERE id=%s",
                    (fs[0]["case"],),
                )
            data = parity()
            assert (
                data["cases"]["outcomes"]["auto_cleared"] == "0"
                and data["cases"]["outcomes"]["stale"] == "1"
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.cases SET rejected_at=clock_timestamp() WHERE id=%s",
                    (fs[0]["case"],),
                )
            data = parity()
            assert (
                data["cases"]["outcomes"]["rejected"] == "1"
                and data["cases"]["freshness"]["stale"] == "1"
            )
            # Snapshot consistency across separately executed component aggregates.
            from src import summary as service

            original = service.projection

            def concurrent(params):
                sql = original(params)
                with cluster.admin() as c:
                    c.execute(
                        "INSERT INTO app.case_revisions(id,organization_id,case_id,revision,invoice_total,currency) VALUES(%s,%s,%s,2,12345,'USD')",
                        (uuid4(), org, fs[1]["case"]),
                    )
                    c.execute(
                        "UPDATE app.cases SET input_revision=2,accepted_is_stale=true WHERE id=%s",
                        (fs[1]["case"],),
                    )
                return sql

            service.projection = concurrent
            try:
                before = get("/summary?batch_id=" + str(batch), fixture_write=True)[
                    "amount_under_review"
                ]
            finally:
                service.projection = original
            after = get("/summary?batch_id=" + str(batch))["amount_under_review"]
            assert before != after, "Snapshot must retain pre-concurrent-write amounts"
            # Only this deliberately injected concurrent write bypasses GET fingerprints.
            with cluster.admin() as c:
                c.execute(
                    "DELETE FROM app.memberships WHERE user_id=%s",
                    (user,),
                )
            get("/summary", 403)
            get(f"/batches/{batch}/evaluation", 403)
            assert client.get("/health").status_code == 200
        engine = create_engine(target.url("app"), hide_parameters=True)
        try:
            with engine.begin() as c:
                c.exec_driver_sql("SET LOCAL ROLE xs_app")
                c.execute(
                    text(
                        "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:user,true)"
                    ),
                    dict(org=str(org), user=str(user)),
                )
                try:
                    with c.begin_nested():
                        c.exec_driver_sql("SELECT * FROM evaluation.labels")
                except Exception as failure:
                    assert getattr(failure.orig, "sqlstate", None) == "42501"
                else:
                    raise AssertionError("Runtime read evaluation labels")
            # Populate a separate batch for representative query shape, not a production claim.
            with cluster.admin() as c:
                c.execute(
                    "INSERT INTO app.source_records(id,organization_id,document_id,record_kind,source_record_id,schema_version) SELECT gen_random_uuid(),%s,%s,'invoice','PERF-'||n,'1' FROM generate_series(1,1000) n",
                    (org, doc),
                )
                c.execute(
                    "INSERT INTO app.cases(id,organization_id,batch_id,source_record_id,business_pack_id,pack_version) SELECT id,organization_id,%s,id,'procure_to_pay','1' FROM app.source_records WHERE organization_id=%s AND source_record_id LIKE 'PERF-%%'",
                    (empty_batch, org),
                )
                c.execute(
                    "INSERT INTO app.case_revisions(id,organization_id,case_id,revision,invoice_number) SELECT gen_random_uuid(),organization_id,id,1,'PERF' FROM app.cases WHERE batch_id=%s",
                    (empty_batch,),
                )
                c.execute("ANALYZE app.cases")
            with engine.begin() as c:
                c.exec_driver_sql("SET LOCAL ROLE xs_app")
                c.execute(
                    text(
                        "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:user,true)"
                    ),
                    dict(org=str(org), user=str(user)),
                )
                params = dict(org=org, batch=empty_batch)
                sql = projection(params)
                start = time.monotonic()
                plan = c.execute(
                    text(
                        "EXPLAIN (ANALYZE,FORMAT JSON) "
                        + sql
                        + "SELECT count(*) FROM projected"
                    ),
                    params,
                ).scalar()
                elapsed = time.monotonic() - start
                assert plan[0]["Plan"]["Actual Rows"] == 1 and elapsed < 10, (
                    plan,
                    elapsed,
                )
                print(
                    f"PASS 042: 1,000-case aggregate plan {plan[0]['Plan']['Node Type']}, execution {plan[0]['Execution Time']:.1f}ms, wall {elapsed:.2f}s",
                    flush=True,
                )
        finally:
            engine.dispose()
    print(
        "PASS 042: real role reads, tenant denial, exact coverage, queue parity, state precedence, shared findings, snapshot, read-only records and label isolation",
        flush=True,
    )


def connected_summary(client, org, batch):
    """Run on 050's real producer/import-backed state, including freshness fences."""
    base = f"/api/v1/organizations/{org}"
    r = client.get(base + f"/batches/{batch}/summary")
    assert r.status_code == 200, r.text
    value = r.json()
    page = client.get(base + f"/cases?batch_id={batch}&limit=100")
    assert page.status_code == 200, page.text
    cases = page.json()["items"]
    assert page.json()["next_cursor"] is None
    assert value["cases"]["total"] == str(len(cases))
    for status, n in value["cases"]["outcomes"].items():
        if status != "denominator":
            assert int(n) == sum(c["status"] == status for c in cases), value
    ev = client.get(base + f"/batches/{batch}/evaluation")
    assert ev.status_code == 200 and ev.json()["availability"] == "unavailable"
    print(
        "PASS 042: connected 038/039/050 summary and queue outcome parity", flush=True
    )


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url())
        run(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
