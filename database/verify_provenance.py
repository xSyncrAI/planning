"""026 acceptance, exclusively on harness-owned disposable PostgreSQL."""

import json
from pathlib import Path
from uuid import uuid4

from alembic import command
from psycopg import errors

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.verify_normalization import run as normalize


def checks(cluster):
    with cluster.admin() as c:
        refs = c.execute(
            "SELECT count(*) FROM app.normalization_references"
        ).fetchone()[0]
        assert refs > 0
        assert (
            c.execute(
                "SELECT count(*) FROM app.field_provenance WHERE "
                "normalization_reference_id IS NOT NULL"
            ).fetchone()[0]
            == refs
        )
        assert (
            c.execute(
                "SELECT count(*) FROM app.field_provenance p JOIN "
                "app.normalization_references r ON "
                "r.id=p.normalization_reference_id WHERE p.text_raw IS "
                "DISTINCT FROM r.text_raw OR p.field_path<>r.field_path "
                "OR p.document_id<>r.document_id OR "
                "p.normalization_id<>r.normalization_id"
            ).fetchone()[0]
            == 0
        )
        assert c.execute(
            "SELECT bool_and(method='deterministic_adapter' AND "
            "method_version='1' AND uncertainty='{"
            + '"status":"not_applicable"'
            + (
                "}'::jsonb) FROM app.field_provenance WHERE norma"
                "lization_reference_id IS NOT NULL"
            )
        ).fetchone()[0]
        assert (
            c.execute(
                "SELECT count(*) FROM app.audit_events e LEFT JOIN "
                "app.intake_event_context x ON x.event_id=e.id WHERE "
                "e.event_type LIKE 'normalization_%' AND x.event_id IS "
                "NULL"
            ).fetchone()[0]
            == 0
        )
        assert c.execute(
            "SELECT coalesce(bool_and(claim_token>0),true) FROM "
            "app.intake_event_context WHERE "
            "context_quality='current' AND document_id IS NOT NULL"
        ).fetchone()[0]
        org, batch, user = c.execute(
            "SELECT organization_id,id,created_by FROM app.batches LIMIT 1"
        ).fetchone()
        client, request, session, event = [uuid4() for _ in range(4)]
        c.execute(
            "INSERT INTO app.clients(id,organization_id,name,"
            "email) VALUES(%s,%s,'Synthetic client','syntheti"
            "c@example.test')",
            (client, org),
        )
        c.execute(
            "INSERT INTO app.upload_requests(id,organization_"
            "id,batch_id,client_id,created_by,destination_ema"
            "il,secret_digest,expires_at) VALUES(%s,%s,%s,%s,"
            "%s,'synthetic@example.test',%s,clock_timestamp()"
            "+interval '1 hour')",
            (request, org, batch, client, user, uuid4().bytes + uuid4().bytes),
        )
        c.execute(
            "INSERT INTO app.upload_sessions(id,organization_"
            "id,request_id,secret_digest,expires_at) VALUES(%"
            "s,%s,%s,%s,clock_timestamp()+interval '1 hour')",
            (session, org, request, uuid4().bytes + uuid4().bytes),
        )
        c.execute(
            "INSERT INTO app.audit_events(id,organization_id,"
            "actor_kind,upload_session_id,event_type,correlat"
            "ion_id,metadata) VALUES(%s,%s,'client',%s,'submi"
            "ssion_finalized',%s,'{}')",
            (event, org, session, uuid4()),
        )
        assert c.execute(
            "SELECT batch_id,request_id,client_id,upload_sess"
            "ion_id FROM app.intake_event_context WHERE event"
            "_id=%s",
            (event,),
        ).fetchone() == (batch, request, client, session)
        for metadata in (
            {"password": "SECRET_SENTINEL"},
            {"reason": "RAW_EVIDENCE_SENTINEL"},
            {"records": "COOKIE_SENTINEL"},
        ):
            try:
                c.execute(
                    "INSERT INTO app.audit_events(id,organization_id,"
                    "actor_kind,service_name,event_type,correlation_i"
                    "d,metadata) VALUES(%s,%s,'service','evidence-nor"
                    "malizer','normalization_failed',%s,%s)",
                    (uuid4(), org, uuid4(), json.dumps(metadata)),
                )
            except errors.InvalidParameterValue:
                pass
            else:
                raise AssertionError("secret or raw input entered audit")
        # Runtime roles cannot rewrite history or invoke generic mapping helpers.
        for role in ("xs_app", "xs_auth", "xs_client", "xs_sync"):
            for func in (
                "app.record_intake_provenance(uuid,uuid)",
                "app.record_intake_event(uuid,boolean)",
            ):
                assert not c.execute(
                    "SELECT has_function_privilege(%s,%s,'EXECUTE')", (role, func)
                ).fetchone()[0]
        for table in ("field_provenance", "intake_event_context", "audit_events"):
            assert not c.execute(
                "SELECT has_table_privilege('xs_app',%s,'UPDATE') OR "
                "has_table_privilege('xs_app',%s,'DELETE')",
                ("app." + table, "app." + table),
            ).fetchone()[0]
        row = c.execute(
            "SELECT organization_id,normalization_reference_id FROM "
            "app.field_provenance WHERE normalization_reference_id "
            "IS NOT NULL LIMIT 1"
        ).fetchone()
        try:
            c.execute(
                "UPDATE app.field_provenance SET method='forged' WHERE "
                "normalization_reference_id=%s",
                (row[1],),
            )
        except errors.ObjectNotInPrerequisiteState:
            pass
        else:
            raise AssertionError("immutable provenance rewritten")
        try:
            c.execute(
                "INSERT INTO "
                "app.field_provenance(id,organization_id,normalization_"
                "reference_id,field_path,location_kind,method) "
                "VALUES(%s,%s,%s,'x','csv','forged')",
                (uuid4(), row[0], row[1]),
            )
        except errors.CheckViolation:
            pass
        else:
            raise AssertionError("invalid target accepted")
    print(
        "PASS exact reference coverage, typed lineage, "
        "immutable history and narrow helper authority",
        flush=True,
    )


def read_checks(cluster):
    import secrets
    import tempfile

    from fastapi.testclient import TestClient
    from src.accounts import AccountStore
    from src.apis import create_app
    from src.apis.accounts import Registration
    from src.config import Settings

    with tempfile.TemporaryDirectory(prefix="xs026-") as folder:
        profiles = {}
        for cap in ("auth", "app"):
            path = Path(folder) / (cap + ".json")
            target = cluster.target
            path.write_text(
                json.dumps(
                    dict(
                        host=target.host,
                        port=target.port,
                        database=target.database,
                        capability=cap,
                        **target.credentials[cap],
                    )
                )
            )
            profiles[cap] = str(path)
        auth = AccountStore(profiles["auth"])
        email = uuid4().hex + "@example.test"
        auth.register(
            Registration(
                name="Synthetic Owner",
                organization_name="Synthetic Org",
                email=email,
                password="synthetic provenance glacier 81",
            ),
            "$argon2id$synthetic",
        )
        with cluster.admin() as c:
            uid = c.execute(
                "UPDATE app.users SET verified_at=now() WHERE ema"
                "il_key=%s RETURNING id",
                (email,),
            ).fetchone()[0]
            org, doc, batch = c.execute(
                "SELECT p.organization_id,p.document_id,o.batch_i"
                "d FROM app.field_provenance p JOIN app.documents"
                " d ON d.id=p.document_id JOIN app.ingestion_occu"
                "rrences o ON o.id=d.occurrence_id WHERE p.normal"
                "ization_reference_id IS NOT NULL "
                "AND d.state IN ('validated','finalized') "
                "AND EXISTS (SELECT 1 FROM app.intake_operations a "
                "WHERE a.organization_id=d.organization_id "
                "AND a.occurrence_id=d.occurrence_id AND a.state='admitted') "
                "AND EXISTS (SELECT 1 FROM app.document_validations v "
                "JOIN app.document_normalizations n "
                "ON n.organization_id=v.organization_id "
                "AND n.document_id=v.document_id "
                "WHERE v.organization_id=d.organization_id AND v.document_id=d.id "
                "AND v.state='succeeded' AND n.state='succeeded' "
                "AND v.policy_version='evidence-v1' "
                "AND n.policy_version=v.policy_version "
                "AND v.validated_hash=d.content_hash "
                "AND n.validated_hash=v.validated_hash) LIMIT 1"
            ).fetchone()
            c.execute(
                "INSERT INTO app.memberships(id,organization_id,u"
                "ser_id,role) VALUES(%s,%s,%s,'owner')",
                (uuid4(), org, uid),
            )
        cookie, proof, secret, newproof = [secrets.token_urlsafe(32) for _ in range(4)]
        auth.bootstrap(cookie, proof, None)
        login = auth.begin_login(email, "192.0.2.26")
        assert (
            auth.finish_login(
                login["attempt_id"], True, cookie, proof, secret, newproof
            )["status"]
            == "authenticated"
        )
        app = create_app(
            Settings(
                _env_file=None,
                environment="test",
                account_local_http=True,
                business_database_file=profiles["app"],
            )
        )
        prefix = f"/api/v1/organizations/{org}"
        url = prefix + f"/documents/{doc}/provenance"
        audit = prefix + f"/batches/{batch}/audit-events"
        with TestClient(app) as client:
            assert client.get(url).status_code == 401
            client.cookies.set("xs_owner_local", secret)
            for role in ("owner", "reviewer", "viewer"):
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.memberships SET role=%s WHERE organiz"
                        "ation_id=%s AND user_id=%s",
                        (role, org, uid),
                    )
                r = client.get(url)
                assert r.status_code == 200, r.text
                assert r.json()["availability"] == "available"
                assert r.headers["cache-control"] == "no-store"
                assert client.get(audit).status_code == 200
            with cluster.admin() as c:
                for _ in range(3):
                    c.execute(
                        "INSERT INTO app.audit_events(id,organization_id,"
                        "actor_kind,service_name,event_type,correlation_i"
                        "d,metadata,created_at) VALUES(%s,%s,'service','e"
                        "vidence-normalizer','normalization_failed',%s,%s"
                        ",'2000-01-01T00:00:00Z')",
                        (
                            uuid4(),
                            org,
                            uuid4(),
                            json.dumps(
                                dict(document_id=str(doc), reason="invalid_mapping")
                            ),
                        ),
                    )
            audit_ids = []
            audit_cursor = None
            while True:
                body = client.get(
                    audit,
                    params=dict(
                        limit=2, **({"cursor": audit_cursor} if audit_cursor else {})
                    ),
                ).json()
                audit_ids.extend(item["id"] for item in body["items"])
                audit_cursor = body["next_cursor"]
                if audit_cursor is None:
                    break
            with cluster.admin() as c:
                expected_ids = [
                    str(row[0])
                    for row in c.execute(
                        "SELECT a.id FROM app.audit_events a JOIN app.int"
                        "ake_event_context x ON x.event_id=a.id WHERE x.o"
                        "rganization_id=%s AND x.batch_id=%s ORDER BY a.c"
                        "reated_at,a.id",
                        (org, batch),
                    )
                ]
            assert audit_ids == expected_ids and len(audit_ids) == len(set(audit_ids))
            for work_state, reason in (
                ("pending", None),
                ("failed", "invalid_mapping"),
                ("deferred", "extraction_deferred"),
            ):
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.document_normalizations SET state=%s,"
                        "reason=%s WHERE document_id=%s",
                        (work_state, reason, doc),
                    )
                body = client.get(url).json()
                assert body["availability"] == work_state and body["items"] == []
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.document_normalizations SET state='su"
                    "cceeded',reason=NULL,validated_hash=%s WHERE doc"
                    "ument_id=%s",
                    ("c" * 64, doc),
                )
            assert client.get(url).json()["availability"] == "unavailable"
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.document_normalizations SET validated"
                    "_hash=(SELECT content_hash FROM app.documents WH"
                    "ERE id=%s) WHERE document_id=%s",
                    (doc, doc),
                )
            assert client.get(url).json()["availability"] == "available"
            # Page every reference once, including a multi-fragment Unicode citation.
            with cluster.admin() as c:
                normalization, occ = c.execute(
                    "SELECT normalization_id,occurrence_id FROM app.n"
                    "ormalization_references WHERE document_id=%s LIM"
                    "IT 1",
                    (doc,),
                ).fetchone()
                for index in range(70):
                    c.execute(
                        "INSERT INTO app.normalization_references(id,organization_id,"
                        "normalization_id,occurrence_id,document_id,field_path,"
                        "location,text_raw) VALUES(%s,%s,%s,%s,%s,%s,%s,%s)",
                        (
                            uuid4(),
                            org,
                            normalization,
                            occ,
                            doc,
                            f"bounded.{index}",
                            json.dumps(
                                dict(kind="eml", part="body", start=0, end=16000)
                            ),
                            "\\" * 16000,
                        ),
                    )
                ref = uuid4()
                large = "漢字😀\n" * 20000
                c.execute(
                    "INSERT INTO app.normalization_references(id,orga"
                    "nization_id,normalization_id,occurrence_id,docum"
                    "ent_id,field_path,location,text_raw) VALUES(%s,%"
                    "s,%s,%s,%s,'synthetic.body',%s,%s)",
                    (
                        ref,
                        org,
                        normalization,
                        occ,
                        doc,
                        json.dumps(
                            dict(kind="eml", part="body", start=0, end=len(large))
                        ),
                        large,
                    ),
                )
                c.execute(
                    "INSERT INTO app.normalization_references(id,organization_id,"
                    "normalization_id,occurrence_id,document_id,field_path,"
                    "location,text_raw) VALUES(%s,%s,%s,%s,%s,'empty.body',%s,'')",
                    (
                        uuid4(),
                        org,
                        normalization,
                        occ,
                        doc,
                        json.dumps(dict(kind="eml", part="body", start=0, end=0)),
                    ),
                )
            maximum = client.get(url, params={"limit": 100})
            assert maximum.status_code == 200 and len(maximum.content) <= 1024 * 1024
            assert maximum.json()["next_cursor"] is not None
            parts = {}
            seen = set()
            cursor = None
            concurrent = None
            while True:
                r = client.get(
                    url, params=dict(limit=2, **({"cursor": cursor} if cursor else {}))
                )
                assert r.status_code == 200, r.text
                assert len(r.content) <= 1024 * 1024
                body = r.json()
                for item in body["items"]:
                    ident = item["id"]
                    offset = item["fragment_start"]
                    assert (ident, offset) not in seen
                    seen.add((ident, offset))
                    parts[ident] = parts.get(ident, "") + item["text_raw"]
                cursor = body["next_cursor"]
                if cursor and concurrent is None:
                    with cluster.admin() as c:
                        concurrent = uuid4()
                        c.execute(
                            "INSERT INTO app.normalization_references(id,orga"
                            "nization_id,normalization_id,occurrence_id,docum"
                            "ent_id,field_path,location,text_raw) VALUES(%s,%"
                            "s,%s,%s,%s,'later.body',%s,'new')",
                            (
                                concurrent,
                                org,
                                normalization,
                                occ,
                                doc,
                                json.dumps(
                                    dict(kind="eml", part="body", start=0, end=3)
                                ),
                            ),
                        )
                if cursor is None:
                    break
            with cluster.admin() as c:
                expected = {
                    str(row[0]): row[1]
                    for row in c.execute(
                        "SELECT id,text_raw FROM app.field_provenance WHE"
                        "RE organization_id=%s AND document_id=%s AND nor"
                        "malization_reference_id IS NOT NULL "
                        "AND normalization_reference_id<>%s",
                        (org, doc, concurrent),
                    )
                }
            assert parts == expected
            assert client.get(url, params={"cursor": "!"}).status_code == 422
            assert client.get(url, params={"limit": 101}).status_code == 422
            assert (
                client.get(prefix + f"/documents/{uuid4()}/provenance").status_code
                == 404
            )
            with cluster.admin() as c:
                other = c.execute(
                    "SELECT id FROM app.documents WHERE organization_id<>%s LIMIT 1",
                    (org,),
                ).fetchone()[0]
            assert (
                client.get(prefix + f"/documents/{other}/provenance").status_code == 404
            )
            with cluster.admin() as c:
                c.execute("UPDATE app.documents SET state='failed' WHERE id=%s", (doc,))
            assert client.get(url).json()["items"] == []
            assert client.get(url).json()["availability"] == "unavailable"
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.memberships SET revoked_at=now() WHER"
                    "E organization_id=%s AND user_id=%s",
                    (org, uid),
                )
            assert client.get(url).status_code == 403
        auth.close()
    print(
        "PASS real-session read roles, tenant denial, gat"
        "ed citations and exact Unicode fragment reconstr"
        "uction",
        flush=True,
    )


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0010"})
        normalize(cluster)
        migrate(cluster.target, "app", "app_0011")
        from sqlalchemy import create_engine

        from database.provenance_backfill import batch

        engine = create_engine(
            cluster.target.url("app_migration"), hide_parameters=True
        )
        try:
            with engine.begin() as c:
                first = batch(c, 1)
            assert first["references"] == 1
            while True:
                with engine.begin() as c:
                    counts = batch(c, 17)
                if not any(counts.values()):
                    break
            with engine.begin() as c:
                assert batch(c) == dict(references=0, events=0)
        finally:
            engine.dispose()
        checks(cluster)
        normalize(cluster)
        checks(cluster)
        read_checks(cluster)
        config = configuration(cluster.target, "app")
        bad = configuration(cluster.target, "app")
        bad.attributes["disposable_token"] = "wrong"
        try:
            command.downgrade(bad, "app_0010")
        except ValueError:
            pass
        else:
            raise AssertionError("unguarded downgrade")
        with cluster.admin() as c:
            ids = [
                row[0]
                for row in c.execute(
                    "SELECT id FROM app.field_provenance WHERE normal"
                    "ization_reference_id IS NOT NULL LIMIT 2"
                )
            ]
            org = c.execute(
                "SELECT organization_id FROM app.field_provenance WHERE id=%s",
                (ids[0],),
            ).fetchone()[0]
            # Choose a second input within the same tenant.
            ids = [
                row[0]
                for row in c.execute(
                    "SELECT id FROM app.field_provenance WHERE organi"
                    "zation_id=%s LIMIT 2",
                    (org,),
                )
            ]
            link = uuid4()
            c.execute(
                "INSERT INTO app.provenance_inputs(id,organizatio"
                "n_id,derived_id,input_id) VALUES(%s,%s,%s,%s)",
                (link, org, *ids),
            )
        try:
            command.downgrade(config, "app_0010")
        except Exception as exc:
            assert getattr(getattr(exc, "orig", None), "sqlstate", None) == "23503"
        else:
            raise AssertionError("downstream provenance erased")
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT count(*) FROM app.provenance_inputs WHERE id=%s", (link,)
                ).fetchone()[0]
                == 1
            )
            # Only the disposable administrative fixture removes this test edge.
            c.execute("ALTER TABLE app.provenance_inputs DISABLE TRIGGER USER")
            c.execute("DELETE FROM app.provenance_inputs WHERE id=%s", (link,))
            c.execute("ALTER TABLE app.provenance_inputs ENABLE TRIGGER USER")
        command.downgrade(config, "app_0010")
        migrate(cluster.target, "app")
        # Re-adoption of legacy references requires the same explicit bounded
        # backfill as the original upgrade; normal runtime creates new lineage.
        engine = create_engine(
            cluster.target.url("app_migration"), hide_parameters=True
        )
        try:
            while True:
                with engine.begin() as connection:
                    counts = batch(connection, 17)
                if not any(counts.values()):
                    break
        finally:
            engine.dispose()
        normalize(cluster)
        checks(cluster)
        read_checks(cluster)
        print("PASS populated downgrade/re-upgrade and frozen catalog", flush=True)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
