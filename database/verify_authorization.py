"""013 boundary verification against harness-owned PostgreSQL, never developer data."""

# Futures are joined within each iteration before captured values change.
# ruff: noqa: B023

import json
import secrets
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from alembic import command
from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.verify import assert_error


def run(cluster, passed):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from fastapi.testclient import TestClient
    from src.accounts import AccountStore, digest
    from src.apis import create_app
    from src.apis.accounts import Registration
    from src.authorization import AccessDenied, BusinessStore, OwnerRouter, Permission
    from src.config import Settings
    from src.database import transaction

    with tempfile.TemporaryDirectory(prefix="xs013-") as folder:
        target = cluster.target
        profiles = {}
        for capability in ("auth", "app"):
            path = Path(folder) / (capability + ".json")
            path.write_text(
                json.dumps(
                    dict(
                        host=target.host,
                        port=target.port,
                        database=target.database,
                        capability=capability,
                        **target.credentials[capability],
                    )
                )
            )
            profiles[capability] = path
        auth = AccountStore(profiles["auth"])
        business = BusinessStore(profiles["app"])

        def login(key):
            cookie, proof, secret, newproof = [
                secrets.token_urlsafe(32) for _ in range(4)
            ]
            auth.bootstrap(cookie, proof, None)
            attempt = auth.begin_login(key, "192.0.2.13")
            assert (
                auth.finish_login(
                    attempt["attempt_id"], True, cookie, proof, secret, newproof
                )["status"]
                == "authenticated"
            )
            return secret, newproof

        def account():
            key = uuid4().hex + "@example.test"
            auth.register(
                Registration(
                    name="Synthetic Owner",
                    organization_name="Synthetic Org",
                    email=key,
                    password="synthetic authorization glacier 81",
                ),
                "$argon2id$synthetic",
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.users SET verified_at=now() WHERE email_key=%s", (key,)
                )
            secret, proof = login(key)
            ctx = auth.owner_context(secret)
            return (
                key,
                ctx["user"]["id"],
                ctx["memberships"][0]["organization_id"],
                secret,
                proof,
            )

        key, uid, org, secret, proof = account()
        _, _, foreign_org, other_secret, _ = account()
        from uuid import UUID

        org, foreign_org = UUID(org), UUID(foreign_org)
        batch, foreign_batch = uuid4(), uuid4()
        with cluster.admin() as c:
            for bid, oid in [(batch, org), (foreign_batch, foreign_org)]:
                c.execute(
                    "INSERT INTO app.batches(id,organization_id,name,created_by) "
                    "VALUES(%s,%s,%s,%s)",
                    (bid, oid, "Synthetic batch", uid),
                )

        def read(c, p):
            return c.scalars(text("SELECT id FROM app.batches ORDER BY id")).all()

        def execute(
            s=secret, o=org, permission=Permission.READ, p=None, operation=read
        ):
            return business.run(s, o, permission, p, operation)

        def denied(status, **kwargs):
            try:
                execute(**kwargs)
                raise AssertionError("unauthorized operation succeeded")
            except AccessDenied as failure:
                assert failure.status == status

        assert execute() == [batch]
        denied(403, o=foreign_org)
        for foreign in [secrets.token_urlsafe(32), "u" * 43, "p" * 43, "v" * 43]:
            denied(401, s=foreign)
        denied(403, s=other_secret)
        for role in ("viewer", "reviewer", "owner"):
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.memberships SET role=%s WHERE user_id=%s", (role, uid)
                )
            assert execute() == [batch]
            if role == "viewer":
                denied(403, permission=Permission.WRITE, p=proof)
            else:
                assert execute(permission=Permission.WRITE, p=proof) == [batch]
        denied(403, permission=Permission.WRITE, p="z" * 43)
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO app.memberships(id,user_id,organization_id,role) "
                "VALUES(%s,%s,%s,'viewer')",
                (uuid4(), uid, foreign_org),
            )
        assert execute(o=foreign_org) == [foreign_batch]
        denied(403, o=foreign_org, permission=Permission.WRITE, p=proof)
        passed(
            "013 real session role matrix, independent memberships and "
            "credential substitution"
        )

        # Pool context resets on successful completion and on business failure.
        def abort(c, p):
            c.execute(
                text("UPDATE app.batches SET name='rolled back' WHERE id=:id"),
                {"id": batch},
            )
            raise RuntimeError("controlled rollback")

        try:
            execute(permission=Permission.WRITE, p=proof, operation=abort)
        except RuntimeError:
            pass
        with transaction(business.engine, business.settings) as c:
            assert c.scalar(text("SELECT count(*) FROM app.batches")) == 0
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT name FROM app.batches WHERE id=%s", (batch,)
                ).fetchone()[0]
                == "Synthetic batch"
            )
        passed(
            "013 rollback atomicity and no tenant context after pooled commit/rollback"
        )

        # Each competing mutation must actually wait on the authorization locks.
        for kind in ("membership", "role", "logout", "reset", "disabled"):
            secret, proof = login(key)
            if kind == "reset":
                browser, browser_proof, token = [
                    secrets.token_urlsafe(32) for _ in range(3)
                ]
                auth.bootstrap(browser, browser_proof, None)
                assert (
                    auth.request_recovery(
                        key, "198.51.100.13", token, False, browser, browser_proof
                    )
                    == key
                )
                attempt = auth.begin_recovery(
                    token, "198.51.100.13", False, browser, browser_proof
                )
            started = threading.Event()

            def revoke():
                with cluster.admin() as c:
                    pid = c.execute("SELECT pg_backend_pid()").fetchone()[0]
                    state["pid"] = pid
                    started.set()
                    if kind == "membership":
                        c.execute(
                            "UPDATE app.memberships SET revoked_at=now() "
                            "WHERE user_id=%s AND organization_id=%s",
                            (uid, org),
                        )
                    elif kind == "role":
                        c.execute(
                            "UPDATE app.memberships SET role='viewer' WHERE "
                            "user_id=%s AND organization_id=%s",
                            (uid, org),
                        )
                    elif kind == "disabled":
                        c.execute(
                            "UPDATE app.users SET disabled_at=now() WHERE id=%s", (uid,)
                        )
                    else:
                        # Real auth helpers; retain the backend PID for lock evidence.
                        c.execute("SET ROLE xs_auth")
                        if kind == "logout":
                            assert (
                                c.execute(
                                    "SELECT app.logout_owner(%s,%s)",
                                    (digest(secret), digest(proof)),
                                ).fetchone()[0]
                                == "logged_out"
                            )
                        else:
                            assert (
                                c.execute(
                                    "SELECT app.finish_recovery(%s,%s,%s,%s,%s)",
                                    (
                                        attempt["attempt_id"],
                                        "$argon2id$synthetic-reset",
                                        False,
                                        digest(browser),
                                        digest(browser_proof),
                                    ),
                                ).fetchone()[0]
                                == "password_reset"
                            )

            state = {}
            with ThreadPoolExecutor(max_workers=1) as pool:

                def protected(c, p):
                    state["future"] = pool.submit(revoke)
                    assert started.wait(3)
                    deadline = time.monotonic() + 3
                    while time.monotonic() < deadline:
                        with cluster.admin() as observer:
                            blocked = observer.execute(
                                "SELECT cardinality(pg_blocking_pids(%s))>0",
                                (state["pid"],),
                            ).fetchone()[0]
                        if blocked:
                            break
                        time.sleep(0.01)
                    else:
                        state["future"].result(timeout=1)
                        raise AssertionError(
                            "revoker did not wait for transaction authority"
                        )
                    assert not state["future"].done()
                    c.execute(
                        text("UPDATE app.batches SET name='authorized' WHERE id=:id"),
                        {"id": batch},
                    )

                execute(
                    s=secret, permission=Permission.WRITE, p=proof, operation=protected
                )
                state["future"].result(timeout=4)
            denied(
                403 if kind in ("membership", "role") else 401,
                s=secret,
                permission=Permission.WRITE,
                p=proof,
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.memberships SET revoked_at=NULL,role='owner' "
                    "WHERE user_id=%s AND organization_id=%s",
                    (uid, org),
                )
                c.execute("UPDATE app.users SET disabled_at=NULL WHERE id=%s", (uid,))
        passed(
            "013 lock-observed mutation races with "
            "membership/role/logout/reset/disablement"
        )

        secret, proof = login(key)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.owner_sessions SET expires_at=now()-interval '1 "
                "hour',created_at=now()-interval '2 hours' WHERE secret_digest=%s",
                (digest(secret),),
            )
        denied(401, s=secret)
        secret, proof = login(key)
        # Earlier identity resolution cannot authorize later transaction work.
        assert auth.owner_context(secret, org)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.memberships SET revoked_at=now() WHERE "
                "user_id=%s AND organization_id=%s",
                (uid, org),
            )
        denied(403, s=secret)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.memberships SET revoked_at=NULL WHERE user_id=%s "
                "AND organization_id=%s",
                (uid, org),
            )
        with cluster.admin() as c:
            c.execute("UPDATE app.users SET verified_at=NULL WHERE id=%s", (uid,))
        denied(401, s=secret)
        with cluster.admin() as c:
            c.execute("UPDATE app.users SET verified_at=now() WHERE id=%s", (uid,))
            c.execute(
                "UPDATE app.user_credentials SET version=version+1 WHERE user_id=%s",
                (uid,),
            )
        denied(401, s=secret)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.user_credentials SET version=version-1 WHERE user_id=%s",
                (uid,),
            )
        passed("013 expiry, verification/credential fences and stale preflight")

        file_id, foreign_file = uuid4(), uuid4()
        with cluster.admin() as c:
            for oid, bid, did in [
                (org, batch, file_id),
                (foreign_org, foreign_batch, foreign_file),
            ]:
                occurrence = uuid4()
                c.execute(
                    "INSERT INTO app.ingestion_occurrences(id,organization_id,batch_id,"
                    "intake_scope,idempotency_key,payload_fingerprint) "
                    "VALUES(%s,%s,%s,%s,%s,%s)",
                    (
                        occurrence,
                        oid,
                        bid,
                        "owner-batch:" + str(bid),
                        uuid4().hex,
                        "a" * 64,
                    ),
                )
                c.execute(
                    "INSERT INTO app.documents(id,organization_id,occurrence_id,"
                    "storage_key,"
                    "filename,byte_count,state) VALUES(%s,%s,%s,%s,%s,0,'staged')",
                    (did, oid, occurrence, "synthetic/" + did.hex, "synthetic.pdf"),
                )

        # Guarded real HTTP test routes; no production endpoints are introduced.
        origin = "http://127.0.0.1:5173"
        app = create_app(
            Settings(
                _env_file=None,
                environment="test",
                account_local_http=True,
                account_public_origin=origin,
                account_trusted_origins=[origin],
                business_database_file=str(profiles["app"]),
            )
        )
        router = OwnerRouter()
        effects = []

        @router.operation(
            "/orgs/{organization_id}/records/{id}", permission="read", methods=["GET"]
        )
        def get_record(request, c, p):
            value = c.scalar(
                text(
                    "SELECT name FROM app.batches WHERE organization_id=:org "
                    "AND id=CAST(:id AS uuid)"
                ),
                dict(org=p.organization_id, id=request.path_params["id"]),
            )
            if value is None:
                raise AccessDenied(404, "not_found")
            effects.append("open")
            return dict(name=value)

        @router.operation(
            "/orgs/{organization_id}/analysis", permission="write", methods=["POST"]
        )
        def dispatch(request, c, p):
            effects.append("dispatch")
            return dict(status="authorized_intent")

        @router.operation(
            "/orgs/{organization_id}/files/{id}", permission="read", methods=["GET"]
        )
        def file_metadata(request, c, p):
            key = c.scalar(
                text(
                    "SELECT storage_key FROM app.documents "
                    "WHERE organization_id=:org AND id=CAST(:id AS uuid)"
                ),
                dict(org=p.organization_id, id=request.path_params["id"]),
            )
            if key is None:
                raise AccessDenied(404, "not_found")
            effects.append("open_file")
            return dict(authorized=True)

        app.include_router(router)
        with TestClient(app) as client:
            headers = {
                "Cookie": "xs_owner_local=" + secret,
                "Origin": origin,
                "X-CSRF-Token": proof,
            }
            assert (
                client.get(f"/orgs/{org}/records/{batch}", headers=headers).status_code
                == 200
            )
            assert (
                client.get(f"/orgs/{org}/files/{file_id}", headers=headers).status_code
                == 200
            )
            effects.clear()
            assert (
                client.get(
                    f"/orgs/{org}/files/{foreign_file}", headers=headers
                ).status_code
                == 404
            )
            assert (
                client.get(f"/orgs/{org}/files/{uuid4()}", headers=headers).status_code
                == 404
            )
            a = client.get(f"/orgs/{org}/records/{foreign_batch}", headers=headers)
            b = client.get(f"/orgs/{org}/records/{uuid4()}", headers=headers)
            assert a.status_code == b.status_code == 404
            assert a.json()["error"]["code"] == b.json()["error"]["code"] == "not_found"
            for token in ("u" * 43, "p" * 43, "v" * 43):
                bad = {**headers, "Cookie": "xs_owner_local=" + token}
                assert (
                    client.post(f"/orgs/{org}/analysis", headers=bad).status_code == 401
                )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.memberships SET role='viewer' "
                    "WHERE user_id=%s AND organization_id=%s",
                    (uid, org),
                )
            assert (
                client.post(f"/orgs/{org}/analysis", headers=headers).status_code == 403
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.memberships SET role='owner' "
                    "WHERE user_id=%s AND organization_id=%s",
                    (uid, org),
                )
            assert effects == []
            assert a.headers["cache-control"] == "no-store"
            assert "x-correlation-id" in a.headers
            assert (
                client.post(f"/orgs/{org}/analysis", headers=headers).status_code == 200
            )
        unavailable = Path(folder) / "unavailable.json"
        unavailable.write_text(
            json.dumps({**json.loads(profiles["app"].read_text()), "port": 1})
        )
        outage = create_app(
            Settings(
                _env_file=None,
                environment="test",
                account_local_http=True,
                account_public_origin=origin,
                account_trusted_origins=[origin],
                business_database_file=str(unavailable),
            )
        )
        outage.include_router(router)
        effects.clear()
        with TestClient(outage) as client:
            response = client.get(f"/orgs/{org}/records/{batch}", headers=headers)
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "dependency_unavailable"
            assert response.headers["cache-control"] == "no-store"
            assert secret not in response.text and "SELECT" not in response.text
            assert effects == []
        assert "/orgs/{organization_id}/analysis" not in create_app().openapi()["paths"]
        passed(
            "013 real HTTP scoped resources, foreign/missing 404, rejected "
            "dispatch and test-only routes"
        )

        engine = create_engine(target.url("app"), hide_parameters=True)
        try:
            with engine.begin() as c:
                c.exec_driver_sql("SET LOCAL ROLE xs_app")
                for sql in [
                    "SELECT * FROM app.user_credentials",
                    "SELECT * FROM app.owner_sessions",
                    "SET LOCAL ROLE xs_gate",
                    "CREATE TABLE app.forbidden(id int)",
                    "SELECT * FROM workflow.jobs",
                    "SELECT * FROM evaluation.labels",
                ]:
                    assert_error(c, sql)
        finally:
            engine.dispose()
        try:
            BusinessStore(profiles["auth"])
            raise AssertionError("auth credentials accepted for business")
        except ValueError:
            pass
        business.close()
        auth.close()
        passed("013 restricted capability denial and app/auth credential separation")


def main():
    c = DisposableCluster()
    try:
        c.start()
        initialize(c.target, c.admin_url(), revisions={"app": "app_0006"})
        migrate(c.target, "app")
        run(c, lambda message: print("PASS " + message, flush=True))
        command.downgrade(configuration(c.target, "app"), "app_0006")
        migrate(c.target, "app")
        print(
            "PASS 013 prior-head upgrade/downgrade/re-upgrade catalog parity",
            flush=True,
        )
    finally:
        c.close()
    c = DisposableCluster()
    try:
        c.start()
        initialize(c.target, c.admin_url())
        migrate(c.target, "app")
        print("PASS 013 fresh-to-head catalog parity", flush=True)
    finally:
        c.close()


if __name__ == "__main__":
    main()
