"""036 acceptance on harness-owned disposable PostgreSQL only."""

import json
import secrets
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_validation import seed


def fixtures(cluster, org, doc, count=5, *, header_values=None):
    ids = []
    with cluster.admin() as c:
        batch, user = c.execute(
            "SELECT b.id,b.created_by FROM app.documents d JOIN app.ingestion_occurrences o ON o.id=d.occurrence_id JOIN app.batches b ON b.id=o.batch_id WHERE d.id=%s",
            (doc,),
        ).fetchone()
        for i in range(count):
            source, case, revision, line, sourcerow, linerev = [
                uuid4() for _ in range(6)
            ]
            c.execute(
                "INSERT INTO app.source_records(id,organization_id,document_id,record_kind,source_record_id,schema_version) VALUES(%s,%s,%s,'invoice',%s,'fixture-v0.1')",
                (source, org, doc, str(source)),
            )
            c.execute(
                "INSERT INTO app.source_rows(id,organization_id,source_record_id,record_number,payload_raw,fields_raw) VALUES(%s,%s,%s,2,'synthetic','{}')",
                (sourcerow, org, source),
            )
            c.execute(
                "INSERT INTO app.cases(id,organization_id,batch_id,source_record_id,business_pack_id,pack_version,created_at) VALUES(%s,%s,%s,%s,'procure_to_pay','1','2026-11-12T00:00:00Z')",
                (case, org, batch, source),
            )
            c.execute(
                "INSERT INTO app.case_revisions(id,organization_id,case_id,revision,invoice_number,supplier_id,supplier_name,po_number,invoice_total,currency) VALUES(%s,%s,%s,1,%s,'SUP-1','Synthetic supplier','PO-1',%s,%s)",
                (
                    revision,
                    org,
                    case,
                    f"INV-{i}",
                    *(header_values[i] if header_values else ("4200.01", "USD")),
                ),
            )
            c.execute(
                "INSERT INTO app.case_lines(id,organization_id,case_id,source_row_id) VALUES(%s,%s,%s,%s)",
                (line, org, case, sourcerow),
            )
            c.execute(
                'INSERT INTO app.case_line_revisions(id,organization_id,case_id,case_revision_id,line_id,line_number,item_code,quantity,unit_price,line_amount,classifications) VALUES(%s,%s,%s,%s,%s,1,\'ITEM-1\',40.125,100.1234,4200.01,\'{"quantity":"valid","nested":{"storage_key":"PRIVATE_SENTINEL"}}\')',
                (linerev, org, case, revision, line),
            )
            c.execute(
                "INSERT INTO app.case_events(id,organization_id,case_id,event_type,actor_id,metadata,created_at) VALUES(%s,%s,%s,'case_created',%s,'{\"storage_key\":\"PRIVATE_SENTINEL\"}','2026-11-12T00:00:00Z')",
                (uuid4(), org, case, user),
            )
            ids.append(
                dict(
                    case=case,
                    revision=revision,
                    line=line,
                    source=source,
                    sourcerow=sourcerow,
                    linerev=linerev,
                )
            )
            if c.execute(
                "SELECT to_regclass('app.case_revision_link_sets')"
            ).fetchone()[0]:
                c.execute(
                    "INSERT INTO app.case_revision_link_sets "
                    "VALUES(%s,%s,%s,'current')",
                    (org, case, revision),
                )
    return ids, batch, user


def accepted(
    cluster, org, batch, f, *, context_version=1, check_type="price", shared_failed=True
):
    rule, snapshot, analysis, request, result, check, shared = [
        uuid4() for _ in range(7)
    ]
    shared = check  # UUIDs in independent check tables can legally collide.
    with cluster.admin() as c:
        c.execute(
            "INSERT INTO app.rule_sets(id,organization_id,business_pack_id,pack_version,rule_version,definition) VALUES(%s,%s,'procure_to_pay','1',%s,'{}')",
            (rule, org, str(context_version)),
        )
        c.execute(
            "INSERT INTO app.batch_snapshots(id,organization_id,batch_id,context_version,schema_version,composition,content_fingerprint) VALUES(%s,%s,%s,%s,'1',%s,%s)",
            (
                snapshot,
                org,
                batch,
                context_version,
                json.dumps(
                    dict(
                        registry=[],
                        reference_records=[],
                        receipts=[],
                        links=[],
                        findings=[],
                        completeness={},
                    )
                ),
                "a" * 64,
            ),
        )
        c.execute(
            "INSERT INTO app.snapshot_analyses(id,organization_id,batch_id,snapshot_id,rule_set_id,execution_key,evaluator_version) VALUES(%s,%s,%s,%s,%s,'test','1')",
            (analysis, org, batch, snapshot, rule),
        )
        c.execute(
            "INSERT INTO app.analysis_requests(id,organization_id,case_id,batch_id,case_revision_id,snapshot_analysis_id,idempotency_key,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,expected_case_version) VALUES(%s,%s,%s,%s,%s,%s,'test','{}',%s,'1','procure_to_pay','1',1)",
            (request, org, f["case"], batch, f["revision"], analysis, "b" * 64),
        )
        c.execute(
            "INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition,model_version,prompt_version,graph_version) VALUES(%s,%s,%s,%s,'{\"transport_version\":\"synthetic-legacy\"}',%s,'accepted','stub','1','1')",
            (result, org, f["case"], request, "c" * 64),
        )
        c.execute(
            "UPDATE app.cases SET accepted_result_id=%s,last_accepted_outcome='awaiting_review',processing='completed' WHERE id=%s",
            (result, f["case"]),
        )
        c.execute(
            'INSERT INTO app.check_results(id,organization_id,case_id,result_id,line_id,check_type,execution_state,result,reason_code,compared_values) VALUES(%s,%s,%s,%s,%s,%s,\'completed\',\'fail\',%s,\'{"invoice":"105.00","po":"100.00","difference":"5.00"}\')',
            (
                check,
                org,
                f["case"],
                result,
                f["line"],
                check_type,
                "price_mismatch" if check_type == "price" else check_type,
            ),
        )
        c.execute(
            "INSERT INTO app.po_line_check_results(id,organization_id,snapshot_analysis_id,po_line_key,check_type,execution_state,result) VALUES(%s,%s,%s,'PO-1/1','receipt_coverage',%s,%s)",
            (
                shared,
                org,
                analysis,
                "processing_failed" if shared_failed else "completed",
                None if shared_failed else "fail",
            ),
        )
        c.execute(
            "INSERT INTO app.check_participations(id,organization_id,shared_check_id,case_id,line_id,demand_class,quantity) VALUES(%s,%s,%s,%s,%s,'confirmed',40.125)",
            (uuid4(), org, shared, f["case"], f["line"]),
        )
        c.execute(
            "INSERT INTO app.field_provenance(id,organization_id,document_id,case_revision_id,check_result_id,field_path,location_kind,record_number,column_name,text_raw,method) VALUES(%s,%s,%s,%s,%s,'invoice_total','csv',2,'invoice_total',%s,'synthetic')",
            (uuid4(), org, f["doc"], f["revision"], check, "語🙂" * 5000),
        )
        supplier, record, link = [uuid4() for _ in range(3)]
        link = f["source"]  # Source and link identities have separate namespaces.
        c.execute(
            "INSERT INTO app.source_records(id,organization_id,document_id,record_kind,source_record_id,schema_version) VALUES(%s,%s,%s,'supplier',%s,'1')",
            (
                record,
                org,
                f["doc"],
                "SUP-1" if context_version == 1 else f"SUP-1-{context_version}",
            ),
        )
        c.execute(
            "INSERT INTO app.supplier_versions(id,organization_id,source_record_id,schema_version,supplier_id) VALUES(%s,%s,%s,'1','SUP-1')",
            (supplier, org, record),
        )
        c.execute(
            "INSERT INTO app.evidence_links(id,organization_id,case_id,supplier_version_id,state,method) VALUES(%s,%s,%s,%s,'candidate','exact_identifier')",
            (link, org, f["case"], supplier),
        )
        if c.execute("SELECT to_regclass('app.case_revision_link_sets')").fetchone()[0]:
            c.execute(
                "INSERT INTO app.case_revision_evidence_links VALUES(%s,%s,%s,%s)",
                (org, f["case"], f["revision"], link),
            )
    return result, check


def run(cluster):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from fastapi.testclient import TestClient
    from src.accounts import digest
    from src.apis import create_app
    from src.config import Settings

    org, doc = seed(cluster)
    foreign, foreign_doc = seed(cluster)
    fs, batch, user = fixtures(cluster, org, doc)
    foreign_fs, _, _ = fixtures(cluster, foreign, foreign_doc, 1)
    f = fs[0]
    f["doc"] = doc
    result, check = accepted(cluster, org, batch, f)
    with cluster.admin() as c:
        for i in range(105):
            line, rev = uuid4(), uuid4()
            c.execute(
                "INSERT INTO app.case_lines(id,organization_id,case_id,source_row_id) VALUES(%s,%s,%s,%s)",
                (line, org, f["case"], f["sourcerow"]),
            )
            c.execute(
                "INSERT INTO app.case_line_revisions(id,organization_id,case_id,case_revision_id,line_id,line_number,quantity) VALUES(%s,%s,%s,%s,%s,%s,1.001)",
                (rev, org, f["case"], f["revision"], line, i + 2),
            )
            c.execute(
                "INSERT INTO app.case_events(id,organization_id,case_id,event_type,created_at) VALUES(%s,%s,%s,'synthetic_history','2026-11-12T00:00:00Z')",
                (uuid4(), org, f["case"]),
            )
    secret = secrets.token_urlsafe(32)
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
        plan = c.execute(
            "EXPLAIN SELECT id FROM app.cases WHERE organization_id=%s ORDER BY created_at DESC,id DESC LIMIT 26",
            (org,),
        ).fetchall()
        assert any("Limit" in x[0] for x in plan)
    tables = [
        "cases",
        "case_revisions",
        "case_lines",
        "case_line_revisions",
        "evidence_links",
        "analysis_requests",
        "analysis_results",
        "case_decisions",
        "case_events",
    ]

    def counts():
        with cluster.admin() as c:
            return [
                c.execute("SELECT count(*) FROM app." + t).fetchone()[0] for t in tables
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

    before = counts()
    with tempfile.TemporaryDirectory(prefix="xs036-") as folder:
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
        base = f"/api/v1/organizations/{org}/cases"
        with TestClient(app) as client:
            client.cookies.set("xs_owner_local", secret)

            def get(path, code=200, fixture_write=False):
                prior = fingerprints()
                r = client.get(path)
                if not fixture_write:
                    assert fingerprints() == prior, "GET changed business records"
                assert r.status_code == code, (path, r.status_code, r.text[:500])
                assert r.headers["cache-control"] == "no-store"
                assert (
                    len(r.content) <= 1024 * 1024 and "PRIVATE_SENTINEL" not in r.text
                )
                return r.json()

            ready_org, ready_doc = seed(cluster, document_state="validated")
            with cluster.admin() as c:
                ready_batch, ready_user = c.execute(
                    "SELECT b.id,b.created_by FROM app.documents d JOIN app.ingestion_occurrences o ON o.id=d.occurrence_id JOIN app.batches b ON b.id=o.batch_id WHERE d.id=%s",
                    (ready_doc,),
                ).fetchone()
                c.execute(
                    "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'owner'),(%s,%s,%s,'viewer')",
                    (uuid4(), ready_org, ready_user, uuid4(), ready_org, user),
                )
                c.execute(
                    "INSERT INTO app.document_validations(document_id,organization_id,state,detected_profile,validated_hash) VALUES(%s,%s,'succeeded','txt',%s)",
                    (ready_doc, ready_org, "b" * 64),
                )
            engine = create_engine(target.url("app"), hide_parameters=True)
            try:
                with engine.begin() as c:
                    c.exec_driver_sql("SET LOCAL ROLE xs_app")
                    c.execute(
                        text(
                            "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                        ),
                        dict(org=str(ready_org), uid=str(ready_user)),
                    )
                    finalized = c.scalar(
                        text(
                            "SELECT app.finalize_owner_batch(:org,:batch,'synthetic',CAST(:included AS uuid[]),CAST(:excluded AS uuid[]),:correlation)"
                        ),
                        dict(
                            org=ready_org,
                            batch=ready_batch,
                            included=[ready_doc],
                            excluded=[],
                            correlation=uuid4(),
                        ),
                    )
                    assert finalized["receipt"]["state"] == "ready", finalized
            finally:
                engine.dispose()
            assert not get(f"/api/v1/organizations/{ready_org}/cases")["items"]
            # Bulk synthetic queue demonstrates bounded queries with existing grants/indexes.
            with cluster.admin() as c:
                c.execute(
                    "INSERT INTO app.source_records(id,organization_id,document_id,record_kind,source_record_id,schema_version) SELECT gen_random_uuid(),%s,%s,'invoice','PERF-'||n,'1' FROM generate_series(1,1000) n",
                    (ready_org, ready_doc),
                )
                c.execute(
                    "INSERT INTO app.cases(id,organization_id,batch_id,source_record_id,business_pack_id,pack_version) SELECT id,organization_id,%s,id,'procure_to_pay','1' FROM app.source_records WHERE organization_id=%s",
                    (ready_batch, ready_org),
                )
                c.execute(
                    "INSERT INTO app.case_revisions(id,organization_id,case_id,revision,invoice_number) SELECT gen_random_uuid(),organization_id,id,1,'PERF' FROM app.cases WHERE organization_id=%s",
                    (ready_org,),
                )
                c.execute("ANALYZE app.cases")
            perf_base = f"/api/v1/organizations/{ready_org}/cases"
            perf = get(perf_base + "?limit=100")
            assert len(perf["items"]) == 100 and perf["next_url"]
            assert perf["total_count"] == "1000"
            assert get(perf["next_url"])["total_count"] == "1000"
            assert get(perf_base + "?q=no-match")["total_count"] == "0"
            from src.case_inspection import BASE, FIELDS

            engine = create_engine(target.url("app"), hide_parameters=True)
            try:
                with engine.begin() as c:
                    c.exec_driver_sql("SET LOCAL ROLE xs_app")
                    c.execute(
                        text(
                            "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                        ),
                        dict(org=str(ready_org), uid=str(user)),
                    )
                    plan = c.execute(
                        text(
                            "EXPLAIN SELECT "
                            + FIELDS
                            + " "
                            + BASE
                            + " WHERE c.organization_id=:org ORDER BY c.created_at DESC,c.id DESC LIMIT 101"
                        ),
                        dict(org=ready_org),
                    ).all()
                    assert any("Limit" in x[0] for x in plan)
                    count_plan = c.execute(
                        text(
                            "EXPLAIN SELECT count(*) "
                            + BASE
                            + " WHERE c.organization_id=:org"
                        ),
                        dict(org=ready_org),
                    ).all()
                    assert any("Aggregate" in x[0] for x in count_plan)
            finally:
                engine.dispose()
            before = counts()
            page = get(base + "?limit=2")
            items = list(page["items"])
            token = page["next_cursor"]
            while page["next_url"]:
                page = get(page["next_url"])
                items += page["items"]
            assert page["total_count"] == "5"
            cohort = get(base + "?cohort=review_required&limit=1")
            assert cohort["total_count"] == "1", cohort
            assert cohort["items"][0]["status"] == "awaiting_review"
            assert (
                get(
                    base
                    + "?cohort=review_required&type=price&supplier_id=SUP-1&batch_id="
                    + str(batch)
                )["total_count"]
                == "1"
            )
            get(base + "?cohort=review_required&status=awaiting_review", 422)
            get(base + "?cohort=review_required&cursor=" + token, 422)
            # Change an outcome between count and row statements: the endpoint's
            # repeatable-read contract must retain one authorized view.
            from types import SimpleNamespace

            from src.case_inspection import list_cases
            from starlette.datastructures import QueryParams

            engine = create_engine(target.url("app"), hide_parameters=True)
            try:
                with engine.begin() as connection:
                    connection.exec_driver_sql(
                        "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
                    )
                    connection.exec_driver_sql("SET LOCAL ROLE xs_app")
                    connection.execute(
                        text(
                            "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                        ),
                        dict(org=str(org), uid=str(user)),
                    )

                    class ConcurrentChange:
                        def execute(self, statement, params):
                            result_set = connection.execute(statement, params)
                            if str(statement).startswith("SELECT count(*)"):
                                with cluster.admin() as writer:
                                    writer.execute(
                                        "UPDATE app.cases SET rejected_at=now() WHERE id=%s",
                                        (f["case"],),
                                    )
                            return result_set

                    consistent = list_cases(
                        SimpleNamespace(
                            query_params=QueryParams("cohort=review_required")
                        ),
                        ConcurrentChange(),
                        SimpleNamespace(organization_id=org),
                    )
                    assert consistent["total_count"] == "1"
                    assert consistent["items"][0]["status"] == "awaiting_review"
                assert get(base + "?cohort=review_required")["total_count"] == "0"
            finally:
                engine.dispose()
                with cluster.admin() as writer:
                    writer.execute(
                        "UPDATE app.cases SET rejected_at=NULL WHERE id=%s",
                        (f["case"],),
                    )
            assert len(items) == 5 and len({x["id"] for x in items}) == 5
            assert [x["id"] for x in items] == sorted(
                [str(x["case"]) for x in fs], reverse=True
            )
            assert items[0]["invoice_total"] == "4200.01"
            for role in ["owner", "reviewer", "viewer"]:
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.memberships SET role=%s WHERE user_id=%s",
                        (role, user),
                    )
                assert get(base)["items"]
            assert (
                len(
                    get(
                        base
                        + "?status=awaiting_review&type=price&supplier_id=SUP-1&batch_id="
                        + str(batch)
                    )["items"]
                )
                == 1
            )
            assert len(get(base + "?type=processing")["items"]) == 1
            assert not get(base + "?type=quantity")["items"]
            assert not get(base + "?q=INV-%25")["items"]
            assert len(get(base + "?q=INV-")["items"]) == 5
            for suffix in [
                "?limit=1&limit=2",
                "?cursor=bad",
                "?extra=x",
                "?limit=0",
                "?q=other&cursor=" + token,
            ]:
                get(base + suffix, 422)
            get(base + "/" + str(foreign_fs[0]["case"]), 404)
            get(base + "/" + str(uuid4()), 404)
            get(f"/api/v1/organizations/{foreign}/cases", 403)
            detail = get(base + "/" + str(f["case"]))
            assert detail["state"]["current_outcome"] == "awaiting_review"
            assert len(detail["checks"]["items"]) == 2
            assert any(
                x["execution_state"] == "processing_failed" and x["result"] is None
                for x in detail["checks"]["items"]
            )
            assert len(detail["evidence"]["items"]) == 2
            assert get(detail["participations_url"])["items"][0]["quantity"] == "40.125"
            for kind in [
                "lines",
                "checks",
                "evidence",
                "history",
                "citations",
                "participations",
            ]:
                page = get(base + "/" + str(f["case"]) + "/" + kind + "?limit=1")
                count = len(page["items"])
                while page["next_url"]:
                    page = get(page["next_url"])
                    count += len(page["items"])
                if kind in ("checks", "evidence"):
                    assert count == 2
            for kind in ["lines", "history"]:
                page = get(base + "/" + str(f["case"]) + "/" + kind + "?limit=100")
                assert len(page["items"]) == 100 and page["next_url"]
                rest = get(page["next_url"])
                assert len(rest["items"]) == 6
                assert len({x["id"] for x in page["items"] + rest["items"]}) == 106
            assert get(detail["classifications_url"])["encoding"] == "json"
            for x in detail["checks"]["items"]:
                get(x["compared_values_url"])
            # Private/evaluation JSON keys cannot escape via nested fragments.
            private_url = (
                base + "/" + str(f["case"]) + "/values/lines/" + str(f["linerev"])
            )
            get(private_url, 503)
            citation = get(detail["citations_url"])["items"][0]
            part = get(citation["text_url"])
            raw = part["text"]
            while part["next_url"]:
                part = get(part["next_url"])
                raw += part["text"]
            assert raw == "語🙂" * 5000
            # Repeatable-read detail retains one snapshot even if the case changes
            # between its header and collection queries.
            from src import case_inspection

            original = case_inspection.collection
            changed = []

            def concurrent(*args, **kwargs):
                if not changed:
                    with cluster.admin() as c:
                        c.execute(
                            "INSERT INTO app.case_revisions(id,organization_id,case_id,revision,invoice_number) VALUES(%s,%s,%s,2,'CORRECTED')",
                            (uuid4(), org, f["case"]),
                        )
                        c.execute(
                            "UPDATE app.cases SET input_revision=2,accepted_result_id=NULL,last_accepted_outcome=NULL,version=version+1 WHERE id=%s",
                            (f["case"],),
                        )
                    changed.append(True)
                return original(*args, **kwargs)

            case_inspection.collection = concurrent
            try:
                coherent = get(base + "/" + str(f["case"]), fixture_write=True)
                assert coherent["accepted_analysis"]["id"] == str(result)
                assert len(coherent["checks"]["items"]) == 2
            finally:
                case_inspection.collection = original
            assert get(base + "/" + str(f["case"]))["accepted_analysis"] is None
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.cases SET input_revision=1,accepted_result_id=%s,last_accepted_outcome='awaiting_review' WHERE id=%s",
                    (result, f["case"]),
                )
            # A newly inserted case sorts ahead of this live-list cursor and is
            # visible on refresh rather than repeated in subsequent pages.
            first = get(base + "?limit=2")
            added, _, _ = fixtures(cluster, org, doc, 1)
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.cases SET created_at=now() WHERE id=%s",
                    (added[0]["case"],),
                )
            seen = [x["id"] for x in first["items"]]
            page = first
            while page["next_url"]:
                page = get(page["next_url"])
                seen.extend(x["id"] for x in page["items"])
            assert len(seen) == 5 and str(added[0]["case"]) not in seen
            assert get(base)["items"][0]["id"] == str(added[0]["case"])
            # Fixture writes are explicitly outside GET; reset comparison baseline.
            before = counts()
            # Continuation is tied to the revision/result/concurrency identity.
            page = get(base + "/" + str(f["case"]) + "/checks?limit=1")
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.cases SET version=version+1,accepted_is_stale=true WHERE id=%s",
                    (f["case"],),
                )
            get(page["next_url"], 409)
            stale = get(base + "/" + str(f["case"]))
            assert (
                stale["state"]["current_outcome"] is None
                and not stale["accepted_analysis"]["current"]
            )
            assert not get(base + "?type=price")["items"]
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.cases SET accepted_is_stale=false,last_accepted_outcome='auto_cleared',processing='failed' WHERE id=%s",
                    (f["case"],),
                )
            rerun = get(base + "/" + str(f["case"]))
            assert (
                rerun["state"]["current_outcome"] == "auto_cleared"
                and rerun["state"]["processing"] == "failed"
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.cases SET rejected_at=now(),accepted_is_stale=true WHERE id=%s",
                    (f["case"],),
                )
            assert get(base + "/" + str(f["case"]))["status"] == "rejected"
            with cluster.admin() as c:
                c.execute("DELETE FROM app.memberships WHERE user_id=%s", (user,))
            get(base, 403)
            assert client.get("/health").status_code == 200
    assert counts() == before  # All reads preserve business row counts.
    print(
        "PASS 036: real HTTP owner/reviewer/viewer, tenant denial, filters, literal search, keyset pages, exact values, accepted/shared checks, evidence, Unicode fragments, revision conflicts, state and read-only business tables",
        flush=True,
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
