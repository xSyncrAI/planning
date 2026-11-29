"""027 acceptance on harness-owned disposable PostgreSQL only."""

import json
import secrets
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.verify_validation import seed


def run(cluster):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from fastapi.testclient import TestClient
    from src import intake
    from src.accounts import AccountStore
    from src.apis import create_app
    from src.apis.accounts import Registration
    from src.authorization import BusinessStore, Permission
    from src.config import Settings

    engine = create_engine(cluster.target.url("app"), hide_parameters=True)

    def fixture():
        org, doc = seed(cluster, document_state="validated")
        with cluster.admin() as c:
            batch, uid = c.execute(
                "SELECT o.batch_id,b.created_by FROM app.documents d JOIN "
                "app.ingestion_occurrences o ON o.id=d.occurrence_id JOIN "
                "app.batches b ON b.id=o.batch_id WHERE d.id=%s",
                (doc,),
            ).fetchone()
            c.execute(
                "INSERT INTO app.memberships(id,organization_id,user_id,role)"
                " VALUES(%s,%s,%s,'owner')",
                (uuid4(), org, uid),
            )
            c.execute(
                "INSERT INTO app.document_validations(document_id,organizatio"
                "n_id,state,detected_profile,validated_hash) VALUES(%s,%s,'su"
                "cceeded','txt',%s)",
                (doc, org, "b" * 64),
            )
        return org, batch, uid, doc

    def call(f, key="final", inc=None, exc=None):
        org, batch, uid, doc = f
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),"
                    "set_config('xsyncrai.user_id',:uid,true)"
                ),
                dict(org=str(org), uid=str(uid)),
            )
            return c.scalar(
                text(
                    "SELECT app.finalize_owner_batch(:org,:bid,:key,CAST(:inc"
                    " AS uuid[]),CAST(:exc AS uuid[]),:corr)"
                ),
                dict(
                    org=org,
                    bid=batch,
                    key=key,
                    inc=[doc] if inc is None else inc,
                    exc=[] if exc is None else exc,
                    corr=uuid4(),
                ),
            )

    try:
        f = fixture()
        org, batch, uid, doc = f
        bad = uuid4()
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO app.documents(id,organization_id,occurrence_id,s"
                "torage_key,filename,byte_count,content_hash,state,submitted_"
                "ordinal,failure_code) SELECT %s,organization_id,occurrence_i"
                "d,%s,'bad.txt',4,%s,'failed',1,'malware_detected' FROM app.d"
                "ocuments WHERE id=%s",
                (bad, str(bad), "c" * 64, doc),
            )
            c.execute(
                "INSERT INTO app.document_validations(document_id,organizatio"
                "n_id,state,reason) VALUES(%s,%s,'failed','malware_detected')",
                (bad, org),
            )
        assert call(f)["error"] == "batch_not_ready"
        assert call(f, inc=[doc, bad])["error"] == "batch_not_ready"
        # A failure at audit insertion must roll back the whole publication.
        with cluster.admin() as c:
            c.execute(
                "CREATE FUNCTION app.test027_abort() RETURNS trigger LANGUAGE"
                " plpgsql AS $$ BEGIN IF NEW.event_type='batch_finalized' THE"
                "N RAISE EXCEPTION 'injected failure'; END IF; RETURN NEW; EN"
                "D $$"
            )
            c.execute(
                "CREATE TRIGGER test027_abort BEFORE INSERT ON app.audit_even"
                "ts FOR EACH ROW EXECUTE FUNCTION app.test027_abort()"
            )
        try:
            call(f, exc=[bad])
        except DBAPIError:
            pass
        else:
            raise AssertionError("injected failure committed")
        with cluster.admin() as c:
            assert (
                c.execute("SELECT count(*) FROM app.batch_finalizations").fetchone()[0]
                == 0
            )
            assert (
                c.execute(
                    "SELECT state FROM app.batches WHERE id=%s", (batch,)
                ).fetchone()[0]
                == "staging"
            )
            c.execute("DROP TRIGGER test027_abort ON app.audit_events")
            c.execute("DROP FUNCTION app.test027_abort()")
        with ThreadPoolExecutor(2) as pool:
            results = list(pool.map(lambda _: call(f, exc=[bad]), range(2)))
        assert sorted(r["replay"] for r in results) == [False, True]
        receipt = results[0]["receipt"]
        assert results[1]["receipt"] == receipt
        assert call(f, exc=[bad])["receipt"] == receipt
        assert call(f, key="other", exc=[bad])["error"] == "batch_closed"
        assert call(f, inc=[bad], exc=[doc])["error"] == "idempotency_conflict"
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT state FROM app.documents WHERE id=%s", (doc,)
                ).fetchone()[0]
                == "finalized"
            )
            assert (
                c.execute(
                    "SELECT state FROM app.documents WHERE id=%s", (bad,)
                ).fetchone()[0]
                == "failed"
            )
            assert (
                c.execute(
                    "SELECT count(*) FROM app.audit_events WHERE event_type='"
                    "batch_finalized' AND organization_id=%s",
                    (org,),
                ).fetchone()[0]
                == 1
            )
            assert (
                c.execute(
                    "SELECT count(*) FROM app.intake_event_context WHERE batch_id=%s",
                    (batch,),
                ).fetchone()[0]
                == 1
            )
            assert (
                c.execute(
                    "SELECT count(*) FROM app.cases WHERE organization_id=%s", (org,)
                ).fetchone()[0]
                == 0
            )
            assert (
                c.execute(
                    "SELECT count(*) FROM app.batch_finalization_documents WH"
                    "ERE batch_id=%s",
                    (batch,),
                ).fetchone()[0]
                == 2
            )
        # Runtime cannot mutate receipt tables, even with valid context.
        with engine.connect() as c:
            for sql in (
                "INSERT INTO app.batch_finalizations(id) VALUES(gen_random_uuid())",
                "DELETE FROM app.batch_finalizations",
                "UPDATE app.batch_finalization_documents SET disposition='included'",
            ):
                try:
                    with c.begin():
                        c.exec_driver_sql("SET LOCAL ROLE xs_app")
                        c.exec_driver_sql(sql)
                except DBAPIError as e:
                    assert e.orig.sqlstate == "42501"
                else:
                    raise AssertionError("receipt write allowed")
        print(
            "PASS atomic mixed finalization, concurrent/lost response replay,"
            " immutable receipts and lineage",
            flush=True,
        )

        # Live initial transfer blocks; expired transfers cannot publish.
        f2 = fixture()
        org2, batch2, uid2, doc2 = f2
        op, attempt = uuid4(), uuid4()
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO app.intake_operations(id,organization_id,batch_i"
                "d,intake_scope,idempotency_key,state) VALUES(%s,%s,%s,%s,'li"
                "ve','receiving')",
                (op, org2, batch2, "owner-batch:" + str(batch2)),
            )
            c.execute(
                "INSERT INTO app.intake_attempts(id,organization_id,operation"
                "_id,kind,state) VALUES(%s,%s,%s,'initial','receiving')",
                (attempt, org2, op),
            )
        assert call(f2)["error"] == "batch_not_ready"
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.intake_attempts SET deadline=clock_timestamp()-in"
                "terval '1 second' WHERE id=%s",
                (attempt,),
            )
        assert not call(f2)["replay"]
        # Administrative fence locks serialize the finalization decision.
        f3 = fixture()
        org3, batch3, uid3, doc3 = f3
        with cluster.admin() as admin, ThreadPoolExecutor(1) as pool:
            admin.execute("BEGIN")
            admin.execute(
                "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                (org3,),
            )
            future = pool.submit(call, f3)
            time.sleep(0.15)
            assert not future.done()
            admin.commit()
            assert future.result()["error"] == "batch_not_ready"
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                (org3,),
            )
            c.execute(
                "UPDATE app.document_validations SET validated_hash=%s WHERE "
                "document_id=%s",
                ("d" * 64, doc3),
            )
        assert call(f3)["error"] == "batch_not_ready"
        # A committed membership revocation prevents new publication and replay.
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.memberships SET revoked_at=clock_timestamp() WHER"
                "E user_id=%s",
                (uid,),
            )
        try:
            call(f, exc=[bad])
        except DBAPIError as e:
            assert e.orig.sqlstate == "42501"
        else:
            raise AssertionError("revoked replay allowed")
        print(
            "PASS live upload, expiry, fence race, attestation identity and r"
            "evoked replay",
            flush=True,
        )

        # Set canonicalization and deferred PDF remain independent of intake readiness.
        fp = fixture()
        op, bp, up, dp = fp
        pdf = uuid4()
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO app.documents(id,organization_id,occurrence_id,s"
                "torage_key,filename,byte_count,content_hash,state,submitted_"
                "ordinal) SELECT %s,organization_id,occurrence_id,%s,'invoice"
                ".pdf',4,%s,'validated',1 FROM app.documents WHERE id=%s",
                (pdf, str(pdf), "e" * 64, dp),
            )
            c.execute(
                "INSERT INTO app.document_validations(document_id,organizatio"
                "n_id,state,detected_profile,validated_hash) VALUES(%s,%s,'su"
                "cceeded','pdf',%s)",
                (pdf, op, "e" * 64),
            )
        first = call(fp, inc=[pdf, dp])
        assert not first["replay"]
        assert call(fp, inc=[dp, pdf])["receipt"] == first["receipt"]
        # A conflicting validation attestation commit serializes before promotion.
        fr = fixture()
        orgr, br, ur, dr = fr
        with cluster.admin() as admin, ThreadPoolExecutor(1) as pool:
            admin.execute("BEGIN")
            admin.execute(
                "UPDATE app.document_validations SET validated_hash=%s WHERE "
                "document_id=%s",
                ("f" * 64, dr),
            )
            future = pool.submit(call, fr)
            time.sleep(0.15)
            assert not future.done()
            admin.commit()
            assert future.result()["error"] == "batch_not_ready"
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            found_pdf = False
            for _ in range(20):
                claim = c.scalar(text("SELECT app.claim_normalization()"))
                if claim is None:
                    break
                descriptor = c.scalar(
                    text(
                        "SELECT app.normalization_descriptor(CAST(:org AS uui"
                        "d),CAST(:doc AS uuid),:token)"
                    ),
                    dict(
                        org=claim["organization_id"],
                        doc=claim["document_id"],
                        token=claim["claim_token"],
                    ),
                )
                reason = (
                    "extraction_deferred"
                    if descriptor["profile"] == "pdf"
                    else "unsupported_layout"
                )
                found_pdf = found_pdf or claim["document_id"] == str(pdf)
                assert c.scalar(
                    text(
                        "SELECT app.fail_normalization(CAST(:org AS uuid),CAS"
                        "T(:doc AS uuid),:token,:reason)"
                    ),
                    dict(
                        org=claim["organization_id"],
                        doc=claim["document_id"],
                        token=claim["claim_token"],
                        reason=reason,
                    ),
                )
            assert found_pdf
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT state FROM app.document_normalizations WHERE docu"
                    "ment_id=%s",
                    (pdf,),
                ).fetchone()[0]
                == "deferred"
            )
            assert (
                c.execute(
                    "SELECT state FROM app.batches WHERE id=%s", (bp,)
                ).fetchone()[0]
                == "ready"
            )
            for role in ("xs_auth", "xs_client", "xs_sync"):
                assert not c.execute(
                    "SELECT has_function_privilege(%s,'app.finalize_owner_bat"
                    "ch(uuid,uuid,text,uuid[],uuid[],uuid)','EXECUTE')",
                    (role,),
                ).fetchone()[0]
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            assert c.scalar(text("SELECT count(*) FROM app.batch_finalizations")) == 0
        print(
            "PASS canonical sets, deferred finalized PDF, attestation race an"
            "d capability isolation",
            flush=True,
        )

        # HTTP uses real owner sessions.
        with tempfile.TemporaryDirectory(prefix="xs027-") as folder:
            root = Path(folder).resolve()
            profiles = {}
            for cap in ("auth", "app"):
                path = root / (cap + ".json")
                t = cluster.target
                path.write_text(
                    json.dumps(
                        dict(
                            host=t.host,
                            port=t.port,
                            database=t.database,
                            capability=cap,
                            **t.credentials[cap],
                        )
                    )
                )
                profiles[cap] = path
            auth = AccountStore(profiles["auth"])
            email = uuid4().hex + "@example.test"
            auth.register(
                Registration(
                    name="Synthetic owner",
                    organization_name="Synthetic org",
                    email=email,
                    password="synthetic finalization glacier 81",
                ),
                "$argon2id$synthetic",
            )
            with cluster.admin() as c:
                user = c.execute(
                    "UPDATE app.users SET verified_at=now() WHERE email_key=%"
                    "s RETURNING id",
                    (email,),
                ).fetchone()[0]
            cookie, proof, secret, csrf = [secrets.token_urlsafe(32) for _ in range(4)]
            auth.bootstrap(cookie, proof, None)
            login = auth.begin_login(email, "192.0.2.27")
            assert (
                auth.finish_login(
                    login["attempt_id"], True, cookie, proof, secret, csrf
                )["status"]
                == "authenticated"
            )
            f4 = fixture()
            org4, batch4, uid4, doc4 = f4
            with cluster.admin() as c:
                c.execute(
                    "INSERT INTO app.memberships(id,organization_id,user_id,r"
                    "ole) VALUES(%s,%s,%s,'owner')",
                    (uuid4(), org4, user),
                )
            app = create_app(
                Settings(
                    _env_file=None,
                    environment="test",
                    account_local_http=True,
                    business_database_file=str(profiles["app"]),
                    intake_quarantine_root=str(root),
                )
            )
            url = f"/api/v1/organizations/{org4}/batches/{batch4}"
            body = dict(included_document_ids=[str(doc4)], excluded_document_ids=[])
            headers = {
                "Origin": "http://testserver",
                "X-CSRF-Token": csrf,
                "Idempotency-Key": "http-final",
            }
            with TestClient(app) as client:
                assert (
                    client.post(
                        url + "/finalize", json=body, headers=headers
                    ).status_code
                    == 401
                )
                client.cookies.set("xs_owner_local", secret)
                assert client.post(url + "/finalize", json=body).status_code == 403
                headers["Origin"] = app.state.settings.account_trusted_origins[0]
                assert (
                    client.post(
                        url + "/finalize",
                        json={**body, "included_document_ids": [str(doc4)] * 2},
                        headers=headers,
                    ).status_code
                    == 422
                )
                assert (
                    client.post(
                        url + "/finalize",
                        json={**body, "included_document_ids": ["invalid"]},
                        headers=headers,
                    ).status_code
                    == 422
                )
                assert (
                    client.post(
                        url + "/finalize",
                        content=b" " * 32769,
                        headers={**headers, "Content-Type": "application/json"},
                    ).status_code
                    == 413
                )
                for role in ("viewer", "reviewer"):
                    with cluster.admin() as c:
                        c.execute(
                            "UPDATE app.memberships SET role=%s WHERE user_id"
                            "=%s AND organization_id=%s",
                            (role, user, org4),
                        )
                    res = client.post(url + "/finalize", json=body, headers=headers)
                    assert res.status_code == (403 if role == "viewer" else 201), (
                        res.status_code,
                        res.text,
                    )
                # Collection reads reauthorize owner/reviewer/viewer independently.
                collection_base = f"/api/v1/organizations/{org4}"
                for role in ("owner", "reviewer", "viewer"):
                    with cluster.admin() as c:
                        c.execute(
                            "UPDATE app.memberships SET role=%s WHERE user_id=%s "
                            "AND organization_id=%s",
                            (role, user, org4),
                        )
                    listed = client.get(collection_base + "/batches?limit=1")
                    assert listed.status_code == 200, listed.text
                    docs = client.get(collection_base + f"/documents?batch_id={batch4}")
                    assert docs.status_code == 200, docs.text
                    assert docs.json()["items"][0]["disposition"] == "included"
                    assert "storage_key" not in docs.text
                    unknown = client.get(
                        collection_base + f"/documents?batch_id={uuid4()}"
                    )
                    assert unknown.status_code == 404
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.memberships SET role='owner' WHERE user_id=%s AND"
                        " organization_id=%s",
                        (user, org4),
                    )
                saved = res.json()
                assert (
                    client.post(url + "/finalize", json=body, headers=headers).json()
                    == saved
                )
                assert (
                    client.post(
                        url + "/finalize", json=body, headers=headers
                    ).status_code
                    == 200
                )
                inspection = client.get(url)
                assert inspection.status_code == 200, inspection.text
                assert inspection.json()["finalization"]["id"] == saved["id"]
                assert client.get(url + "/audit-events").status_code == 200
                assert (
                    client.post(
                        url + "/documents",
                        files=[("files", ("x.txt", b"new", "text/plain"))],
                        headers={**headers, "Idempotency-Key": "new"},
                    ).status_code
                    == 409
                )
                foreign = url.replace(str(batch4), str(uuid4()))
                assert (
                    client.post(
                        foreign + "/finalize", json=body, headers=headers
                    ).status_code
                    == 404
                )
                # Real bytes and admission mappings survive finalization.
                created = client.post(
                    f"/api/v1/organizations/{org4}/batches",
                    json={"name": "Mixed real intake"},
                    headers=headers,
                )
                assert created.status_code == 201, created.text
                real_batch = created.json()["id"]
                real_url = url.replace(str(batch4), real_batch)
                upload_files = [
                    ("files", ("good.txt", b"synthetic evidence", "text/plain")),
                    ("files", ("bad.txt", b"synthetic rejected", "text/plain")),
                ]
                upload_headers = {**headers, "Idempotency-Key": "real-upload"}
                admitted = client.post(
                    real_url + "/documents", files=upload_files, headers=upload_headers
                )
                assert admitted.status_code == 201, admitted.text
                mapping = admitted.json()
                good, rejected = mapping["document_ids"]
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.documents SET state=CASE WHEN id=%s THEN "
                        "'validated' ELSE 'failed' END,failure_code=CASE WHEN"
                        " id=%s THEN NULL ELSE 'malware_detected' END WHERE i"
                        "d=ANY(%s::uuid[])",
                        (good, good, [good, rejected]),
                    )
                    c.execute(
                        "INSERT INTO app.document_validations(document_id,org"
                        "anization_id,state,detected_profile,validated_hash,r"
                        "eason) SELECT id,organization_id,CASE WHEN id=%s THE"
                        "N 'succeeded' ELSE 'failed' END,'txt',CASE WHEN id=%"
                        "s THEN content_hash ELSE NULL END,CASE WHEN id=%s TH"
                        "EN NULL ELSE 'malware_detected' END FROM app.documen"
                        "ts WHERE id=ANY(%s::uuid[])",
                        (good, good, good, [good, rejected]),
                    )
                done = client.post(
                    real_url + "/finalize",
                    json={
                        "included_document_ids": [good],
                        "excluded_document_ids": [rejected],
                    },
                    headers=headers,
                )
                assert done.status_code == 201, done.text
                collection = client.get(
                    collection_base + f"/documents?batch_id={real_batch}"
                )
                assert collection.status_code == 200, collection.text
                membership = {
                    d["id"]: d["disposition"] for d in collection.json()["items"]
                }
                assert membership == {good: "included", rejected: "excluded"}

                replay = client.post(
                    real_url + "/documents", files=upload_files, headers=upload_headers
                )
                assert replay.status_code == 200 and replay.json() == mapping, (
                    replay.text
                )
                content_base = f"/api/v1/organizations/{org4}/documents/"
                assert (
                    client.get(content_base + good + "/content").content
                    == b"synthetic evidence"
                )
                assert (
                    client.get(content_base + rejected + "/content").status_code == 409
                )
                assert (
                    client.get(content_base + good + "/provenance").status_code == 200
                )
                # Reader integrity still fails closed after finalization.
                with cluster.admin() as c:
                    storage = c.execute(
                        "SELECT storage_key FROM app.documents WHERE id=%s", (good,)
                    ).fetchone()[0]
                original_file = root / storage
                original_file.write_bytes(b"changed")
                assert client.get(content_base + good + "/content").status_code == 503
                original_file.write_bytes(b"synthetic evidence")
                # Finalized originals can still normalize and publish a disposition.
                with engine.begin() as c:
                    c.exec_driver_sql("SET LOCAL ROLE xs_app")
                    for _ in range(20):
                        claim = c.scalar(text("SELECT app.claim_normalization()"))
                        if claim is None:
                            break
                        reason = "unsupported_layout"
                        assert c.scalar(
                            text(
                                "SELECT app.fail_normalization(CAST(:org AS u"
                                "uid),CAST(:doc AS uuid),:token,:reason)"
                            ),
                            dict(
                                org=claim["organization_id"],
                                doc=claim["document_id"],
                                token=claim["claim_token"],
                                reason=reason,
                            ),
                        )
                current = client.get(real_url).json()
                good_state = next(
                    d
                    for op in current["intakes"]
                    for d in op["documents"]
                    if d["id"] == good
                )
                assert (
                    good_state["state"] == "finalized"
                    and good_state["normalization"]["reason"] == "unsupported_layout"
                )
                # Recover removal before recording cleanup.
                from unittest.mock import patch

                from src import intake_cleanup
                from src.intake_storage import remove_attempt

                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.intake_attempts SET deadline=clock_timest"
                        "amp()-interval '1 second' WHERE organization_id=%s A"
                        "ND kind='replay'",
                        (org4,),
                    )
                recovery_store = BusinessStore(profiles["app"])

                def remove_then_crash(*args):
                    remove_attempt(*args)
                    raise RuntimeError("controlled crash after removal")

                try:
                    with patch.object(
                        intake_cleanup, "remove_attempt", remove_then_crash
                    ):
                        try:
                            intake_cleanup.cleanup(
                                recovery_store, secret, org4, csrf, str(root)
                            )
                        except RuntimeError:
                            pass
                        else:
                            raise AssertionError("cleanup crash not injected")
                    with patch.object(
                        intake_cleanup,
                        "remove_attempt",
                        side_effect=OSError("controlled deletion fault"),
                    ):
                        assert (
                            intake_cleanup.cleanup(
                                recovery_store, secret, org4, csrf, str(root)
                            )["failed"]
                            > 0
                        )
                    assert (
                        intake_cleanup.cleanup(
                            recovery_store, secret, org4, csrf, str(root)
                        )["failed"]
                        == 0
                    )
                finally:
                    recovery_store.close()
                assert original_file.read_bytes() == b"synthetic evidence"
                assert (
                    client.post(
                        real_url + "/documents",
                        files=upload_files,
                        headers=upload_headers,
                    ).json()
                    == mapping
                )

            store = BusinessStore(profiles["app"])
            try:
                result = store.run(
                    secret,
                    org4,
                    Permission.WRITE,
                    csrf,
                    lambda c, p: intake.reserve(c, p, batch4, "new"),
                )
                assert result == {"error": "batch_closed"}
            finally:
                store.close()
                auth.close()
        print(
            "PASS HTTP authority, bounded input, read inspection and closed u"
            "pload gate",
            flush=True,
        )
    finally:
        engine.dispose()


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0011"})
        # Populated upgrade preserves existing evidence.
        seed(cluster)
        migrate(cluster.target, "app", "app_0012")
        config = configuration(cluster.target, "app")
        command.downgrade(config, "app_0011")
        migrate(cluster.target, "app")
        run(cluster)
        try:
            command.downgrade(config, "app_0011")
        except ValueError as e:
            assert "history must be retained" in str(e)
        else:
            raise AssertionError("populated receipt downgrade allowed")
        print(
            "PASS populated upgrade, empty downgrade/re-upgrade and retained "
            "receipt downgrade refusal",
            flush=True,
        )
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
