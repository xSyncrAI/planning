"""Forward registration acceptance against harness-owned PostgreSQL only."""

import json
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text

from database.manage import migrate
from database.verify import assert_error


def run(cluster, passed):
    import sys

    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from fastapi.testclient import TestClient
    from src.accounts import AccountStore
    from src.apis import create_app
    from src.apis.accounts import Registration
    from src.config import Settings
    from src.passwords import HASHER, PasswordService

    target = cluster.target
    with cluster.admin() as c:
        before = c.execute("SELECT id FROM app.users ORDER BY id").fetchall()
    migrate(target, "app")
    migrate(target, "app")
    with cluster.admin() as c:
        assert c.execute("SELECT id FROM app.users ORDER BY id").fetchall() == before
    passed("010 forward/repeat upgrade preserves baseline identities")
    with tempfile.TemporaryDirectory(prefix="xs010-") as folder:
        profile = Path(folder) / "auth.json"
        profile.write_text(
            json.dumps(
                dict(
                    host=target.host,
                    port=target.port,
                    database=target.database,
                    capability="auth",
                    **target.credentials["auth"],
                )
            )
        )
        store = AccountStore(profile)
        password = "synthetic glacier integration 81"
        encoded = PasswordService().hash(password)
        key = "concurrent-" + uuid4().hex + "@example.test"

        barrier = threading.Barrier(4)

        def registration(_):
            data = Registration(
                name="Owner", organization_name="Org", email=key, password=password
            )
            concurrent = AccountStore(profile)
            try:
                barrier.wait(timeout=10)
                concurrent.register(data, encoded)
            finally:
                concurrent.close()

        with ThreadPoolExecutor(max_workers=4) as pool:
            list(pool.map(registration, range(4)))
        with cluster.admin() as c:
            u = c.execute(
                "SELECT id,verified_at FROM app.users WHERE email_key=%s", (key,)
            ).fetchone()
            assert u and u[1] is None
            assert (
                c.execute(
                    "SELECT count(*) FROM app.user_credentials WHERE user_id=%s",
                    (u[0],),
                ).fetchone()[0]
                == 1
            )
            assert (
                c.execute(
                    "SELECT count(*) FROM app.memberships WHERE user_id=%s", (u[0],)
                ).fetchone()[0]
                == 1
            )
        passed(
            "010 concurrent restricted-login duplicate creates one pending aggregate"
        )
        engine = create_engine(target.url("app"), hide_parameters=True)
        with engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE xs_app")
            membership = None
            with cluster.admin() as c:
                membership = c.execute(
                    "SELECT organization_id FROM app.memberships WHERE user_id=%s",
                    (u[0],),
                ).fetchone()[0]
            connection.execute(
                text("SELECT set_config('xsyncrai.user_id',:user,true)"),
                {"user": str(u[0])},
            )
            assert not connection.scalar(
                text("SELECT app.member_access(:org)"), {"org": membership}
            )
        engine.dispose()
        for local in ("İ", "ẞ", "é"):
            address = local + uuid4().hex + "@Example.test"
            data = Registration(
                name="Owner", organization_name="Org", email=address, password=password
            )
            store.register(data, encoded)
            with cluster.admin() as c:
                assert (
                    c.execute(
                        "SELECT email_display FROM app.users WHERE email_key=%s",
                        (address.lower(),),
                    ).fetchone()[0]
                    == address
                )
        passed(
            "010 Unicode email key matches database constraints without alias rewriting"
        )
        # Fail after credential creation, once at each remaining insertion.
        for table in ("organizations", "memberships"):
            with cluster.admin() as c:
                c.execute(
                    "CREATE FUNCTION app.test_fail() RETURNS trigger "
                    "LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected'; END $$"
                )
                c.execute(
                    f"CREATE TRIGGER test_fail BEFORE INSERT ON app.{table} "
                    "FOR EACH ROW EXECUTE FUNCTION app.test_fail()"
                )
            with cluster.admin() as c:
                counts = [
                    c.execute("SELECT count(*) FROM app." + t).fetchone()[0]
                    for t in (
                        "users",
                        "user_credentials",
                        "organizations",
                        "memberships",
                    )
                ]
            email = "rollback-" + uuid4().hex + "@example.test"
            try:
                try:
                    store.register(
                        Registration(
                            name="Owner",
                            organization_name="Org",
                            email=email,
                            password=password,
                        ),
                        encoded,
                    )
                except Exception:
                    pass
                else:
                    raise AssertionError("injected failure did not run")
                with cluster.admin() as c:
                    assert (
                        c.execute(
                            "SELECT count(*) FROM app.users WHERE email_key=%s",
                            (email,),
                        ).fetchone()[0]
                        == 0
                    )
                    after = [
                        c.execute("SELECT count(*) FROM app." + t).fetchone()[0]
                        for t in (
                            "users",
                            "user_credentials",
                            "organizations",
                            "memberships",
                        )
                    ]
                    assert after == counts
            finally:
                with cluster.admin() as c:
                    c.execute(f"DROP TRIGGER test_fail ON app.{table}")
                    c.execute("DROP FUNCTION app.test_fail()")
        passed("010 organization/membership failures roll back all account records")
        cookie, proof = "a" * 43, "b" * 43
        store.bootstrap(cookie, proof, None)
        assert store.valid(cookie, proof) and not store.valid(cookie, "c" * 43)
        second = AccountStore(profile)
        assert second.valid(cookie, proof)
        second.close()
        store.bootstrap("d" * 43, "e" * 43, cookie)
        assert not store.valid(cookie, proof)
        from src.accounts import digest

        with cluster.admin() as c:
            c.execute(
                "UPDATE app.prelogin_csrf_contexts SET "
                "created_at=now()-interval '1 "
                "hour',expires_at=now()-interval '1 second' WHERE cookie_digest=%s",
                (digest("d" * 43),),
            )
        assert not store.valid("d" * 43, "e" * 43)
        assert store.cleanup() >= 1
        passed("010 persisted CSRF replacement, mismatch, expiry and cleanup")
        engine = create_engine(target.url("auth"), hide_parameters=True)
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_auth")
            for sql in (
                "INSERT INTO app.organizations(id,name) "
                "VALUES(gen_random_uuid(),'bad')",
                "SELECT * FROM app.user_credentials",
                "SELECT * FROM app.prelogin_csrf_contexts",
                "SET LOCAL ROLE xs_gate",
                "CREATE TABLE app.bad(id int)",
                "SELECT * FROM workflow.jobs",
                "SELECT * FROM evaluation.labels",
            ):
                assert_error(c, sql)
        engine.dispose()
        for role in ("app", "workflow", "client"):
            engine = create_engine(target.url(role), hide_parameters=True)
            with engine.begin() as c:
                c.exec_driver_sql("SET LOCAL ROLE xs_" + role)
                assert_error(
                    c,
                    "SELECT "
                    "app.register_owner('a@b.test','a@b.test','a','b','$argon2id$bad')",
                )
            engine.dispose()
        passed(
            "010 helper execution and direct-table/cross-service denial with "
            "real logins"
        )
        origin = "http://127.0.0.1:5173"
        settings = Settings(
            _env_file=None,
            environment="test",
            account_local_http=True,
            account_public_origin=origin,
            account_trusted_origins=[origin],
            account_database_file=str(profile),
        )
        accounts = []
        for i in range(2):
            app = create_app(settings)
            with TestClient(app) as client:
                response = client.get("/api/v1/auth/csrf", headers={"Origin": origin})
                assert response.status_code == 200
                headers = {
                    "Origin": origin,
                    "X-CSRF-Token": response.json()["csrf_token"],
                }
                email = f"Owner+{uuid4().hex}@Example.test"
                payload = dict(
                    name="Owner",
                    organization_name="Synthetic Org",
                    email=email,
                    password=password,
                )
                for candidate in (email, " " + email.upper() + " "):
                    payload["email"] = candidate
                    response = client.post(
                        "/api/v1/auth/register", json=payload, headers=headers
                    )
                    assert response.status_code == 202, response.status_code
                    assert response.json() == {"status": "registration_received"}
                    assert "set-cookie" not in response.headers
                accounts.append(email.lower())
                if i == 0:
                    saved = dict(client.cookies)
                    saved_headers = headers
            if i == 0:
                with TestClient(create_app(settings)) as restarted:
                    restarted.cookies.update(saved)
                    assert (
                        restarted.post(
                            "/api/v1/auth/register", json=payload, headers=saved_headers
                        ).status_code
                        == 202
                    )
        with cluster.admin() as c:
            for email in accounts:
                rows = c.execute(
                    "SELECT u.id,u.verified_at,c.password_hash FROM "
                    "app.users u JOIN app.user_credentials c ON "
                    "c.user_id=u.id WHERE u.email_key=%s",
                    (email,),
                ).fetchall()
                assert (
                    len(rows) == 1
                    and rows[0][1] is None
                    and HASHER.verify(password, rows[0][2])
                )
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.owner_sessions WHERE user_id=%s",
                        (rows[0][0],),
                    ).fetchone()[0]
                    == 0
                )
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.account_tokens WHERE user_id=%s",
                        (rows[0][0],),
                    ).fetchone()[0]
                    == 0
                )
        store.close()
        passed(
            "010 real API pending accounts, case/whitespace duplicates, no "
            "session/tokens and app restart persistence"
        )
