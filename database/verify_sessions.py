"""012 acceptance: exclusively harness-owned PostgreSQL targets."""

import json
import secrets
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from alembic import command
from sqlalchemy import create_engine

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.verify import assert_error


def run(cluster, passed):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from src.accounts import AccountStore, digest
    from src.apis.accounts import Registration

    with tempfile.TemporaryDirectory(prefix="xs012-db-") as folder:
        t = cluster.target
        profile = Path(folder) / "auth.json"
        profile.write_text(
            json.dumps(
                dict(
                    host=t.host,
                    port=t.port,
                    database=t.database,
                    capability="auth",
                    **t.credentials["auth"],
                )
            )
        )
        store = AccountStore(profile)

        def account(verified=True):
            key = uuid4().hex + "@example.test"
            store.register(
                Registration(
                    name="Owner",
                    organization_name="Org",
                    email=key,
                    password="synthetic glacier network 81",
                ),
                "$argon2id$synthetic-test-only",
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.users SET verified_at=CASE WHEN %s THEN "
                    "now() ELSE NULL END WHERE email_key=%s",
                    (verified, key),
                )
            return key

        def begin(key, ip="192.0.2.1"):
            return store.begin_login(key, ip)

        def finish(a, correct=True, context=None):
            cookie, proof = context or (
                secrets.token_urlsafe(32),
                secrets.token_urlsafe(32),
            )
            if context is None:
                store.bootstrap(cookie, proof, None)
            session, newproof = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            return (
                store.finish_login(
                    a["attempt_id"], correct, cookie, proof, session, newproof
                ),
                session,
                newproof,
            )

        def clear():
            with cluster.admin() as c:
                c.execute("DELETE FROM app.owner_login_attempts")

        key = account()
        a = begin(key)
        result, s, p = finish(a)
        assert result["status"] == "authenticated"
        context = store.owner_context(s)
        assert context["user"]["email"] == key and len(context["memberships"]) == 1
        org = context["memberships"][0]["organization_id"]
        assert store.owner_context(s, org) and store.owner_context(s, uuid4()) is None
        assert store.valid_owner_proof(s, p)
        assert store.owner_context(secrets.token_urlsafe(32)) is None
        with cluster.admin() as c:
            row = c.execute(
                "SELECT expires_at-created_at,proof_digest FROM "
                "app.owner_sessions WHERE secret_digest=%s",
                (digest(s),),
            ).fetchone()
            assert abs(row[0].total_seconds() - 28800) < 1 and bytes(row[1]) == digest(
                p
            )
        assert finish(a)[0]["status"] == "unauthenticated"
        other_result, s2, p2 = finish(begin(key))
        assert other_result["status"] == "authenticated" and s != s2
        replacement = secrets.token_urlsafe(32)
        assert store.rotate_owner_proof(s, replacement)
        assert not store.valid_owner_proof(s, p) and store.valid_owner_proof(
            s, replacement
        )
        assert store.logout_owner(s, p) == "forbidden"
        assert store.logout_owner(s, replacement) == "logged_out"
        assert store.owner_context(s) is None and store.owner_context(s2)
        assert store.logout_owner(s, replacement) == "unauthenticated"
        passed(
            "012 fresh opaque sessions, fixed expiry, proof rotation, "
            "one-use finalization, logout replay and independent sessions"
        )
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.memberships SET revoked_at=now() WHERE organization_id=%s",
                (org,),
            )
        assert (
            store.owner_context(s2)["memberships"] == []
            and store.owner_context(s2, org) is None
        )
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.users SET disabled_at=now() WHERE email_key=%s", (key,)
            )
        assert store.owner_context(s2) is None
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.users SET disabled_at=NULL,verified_at=NULL "
                "WHERE email_key=%s",
                (key,),
            )
        assert store.owner_context(s2) is None
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.users SET "
                "verified_at=now(),credential_version=2 WHERE email_key=%s",
                (key,),
            )
        assert store.owner_context(s2) is None
        key = account()
        a = begin(key)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.users SET credential_version=2 WHERE email_key=%s", (key,)
            )
        assert finish(a)[0]["status"] == "unauthenticated"
        pending = account(False)
        assert finish(begin(pending))[0]["status"] == "email_verification_required"
        assert finish(begin(pending), False)[0]["status"] == "unauthenticated"
        key = account()
        a = begin(key)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.users SET disabled_at=now() WHERE email_key=%s", (key,)
            )
        assert finish(a)[0]["status"] == "unauthenticated"
        passed(
            "012 membership revocation, disabled/unverified identities, "
            "credential fencing and pending-only correct-password disclosure"
        )
        clear()
        key = account()
        a = begin(key)
        cookie, proof = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        store.bootstrap(cookie, proof, None)
        with cluster.admin() as c:
            c.execute(
                "CREATE FUNCTION app.test_session_fail() RETURNS trigger "
                "LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected'; END $$"
            )
            c.execute(
                "CREATE TRIGGER test_session_fail BEFORE INSERT ON "
                "app.owner_sessions FOR EACH ROW EXECUTE FUNCTION "
                "app.test_session_fail()"
            )
        try:
            try:
                finish(a, context=(cookie, proof))
            except Exception:
                pass
            else:
                raise AssertionError("injected failure did not run")
            assert store.valid(cookie, proof)
            with cluster.admin() as c:
                assert not c.execute(
                    "SELECT failed FROM app.owner_login_attempts WHERE id=%s",
                    (a["attempt_id"],),
                ).fetchone()[0]
        finally:
            with cluster.admin() as c:
                c.execute("DROP TRIGGER test_session_fail ON app.owner_sessions")
                c.execute("DROP FUNCTION app.test_session_fail()")
        assert finish(a, context=(cookie, proof))[0]["status"] == "authenticated"
        a = begin(key)
        cookie, proof = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        store.bootstrap(cookie, proof, None)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.prelogin_csrf_contexts SET created_at=now()-"
                "interval '16 minutes', expires_at=now() WHERE cookie_digest=%s",
                (digest(cookie),),
            )
        assert finish(a, context=(cookie, proof))[0]["status"] == "forbidden"
        passed(
            "012 issuance rollback preserves attempt/context; "
            "expired pre-login cannot issue"
        )
        clear()
        key = account()
        cookie, proof = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        store.bootstrap(cookie, proof, None)
        attempts = [begin(key), begin(key)]

        def concurrent_finish(a):
            other = AccountStore(profile)
            try:
                return other.finish_login(
                    a["attempt_id"],
                    True,
                    cookie,
                    proof,
                    secrets.token_urlsafe(32),
                    secrets.token_urlsafe(32),
                )["status"]
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(concurrent_finish, attempts))
        assert results.count("authenticated") == 1 and results.count("forbidden") == 1
        clear()

        def admit(i):
            other = AccountStore(profile)
            try:
                return other.begin_login(f"unknown{i}@example.test", "198.51.100.1")
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=16) as pool:
            results = list(pool.map(admit, range(16)))
        assert sum("attempt_id" in r for r in results) == 10
        assert all(1 <= r["retry_after"] <= 900 for r in results if "retry_after" in r)
        restarted = AccountStore(profile)
        assert "retry_after" in restarted.begin_login(
            "unknown-restart@example.test", "198.51.100.1"
        )
        restarted.close()
        abandoned = next(r for r in results if "attempt_id" in r)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.owner_login_attempts SET "
                "admitted_at=now()-interval '15 minutes'"
            )
        assert finish(abandoned)[0]["status"] == "unauthenticated"
        assert "attempt_id" in admit(30)
        assert store.cleanup_login() == 10
        clear()
        key = account()
        for i in range(9):
            assert (
                finish(begin(key, f"192.0.2.{i + 1}"), False)[0]["status"]
                == "unauthenticated"
            )
        success = begin(key, "192.0.2.100")
        assert finish(success)[0]["status"] == "authenticated"
        assert "attempt_id" in begin(key, "192.0.2.101")
        assert "retry_after" in begin(key, "192.0.2.102")
        passed(
            "012 independent-store concurrent IP cap, email cap, "
            "failed/unresolved persistence, success release, expiry and cleanup"
        )
        clear()
        key = account()
        result, s, p = finish(begin(key))
        assert result["status"] == "authenticated"
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.owner_sessions SET created_at=now()-interval '9 "
                "hours',expires_at=now() WHERE secret_digest=%s",
                (digest(s),),
            )
        assert store.owner_context(s) is None and not store.rotate_owner_proof(s, p)
        engine = create_engine(t.url("auth"), hide_parameters=True)
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_auth")
            for sql in [
                "SELECT * FROM app.owner_login_attempts",
                "SELECT * FROM app.owner_sessions",
                "SELECT * FROM app.user_credentials",
                "UPDATE app.users SET disabled_at=now()",
                "SET LOCAL ROLE xs_gate",
                "CREATE TABLE app.bad(id int)",
                "SELECT * FROM workflow.jobs",
                "SELECT * FROM evaluation.labels",
            ]:
                assert_error(c, sql)
        engine.dispose()
        store.close()
        passed("012 expiry boundary and real restricted login isolation")


def main():
    c = DisposableCluster()
    try:
        c.start()
        initialize(c.target, c.admin_url(), revisions={"app": "app_0004"})
        with c.admin() as db:
            uid = uuid4()
            db.execute(
                "INSERT INTO app.users(id,email_display,email_key,"
                "display_name,verified_at) "
                "VALUES(%s,'legacy@example.test','legacy@example.test','Legacy',now())",
                (uid,),
            )
            db.execute(
                "INSERT INTO app.owner_sessions(id,user_id,secret_digest,"
                "credential_version,expires_at) "
                "VALUES(%s,%s,%s,1,now()+interval '8 hours')",
                (uuid4(), uid, b"l" * 32),
            )
        migrate(c.target, "app")
        with c.admin() as db:
            assert db.execute(
                "SELECT revoked_at IS NOT NULL AND octet_length(proof_digest)=32 "
                "FROM app.owner_sessions WHERE user_id=%s",
                (uid,),
            ).fetchone()[0]
        command.downgrade(configuration(c.target, "app"), "app_0004")
        migrate(c.target, "app")
        print("PASS 012 upgrade/downgrade/re-upgrade catalog parity")
        run(c, lambda message: print("PASS " + message))
    finally:
        c.close()
    c = DisposableCluster()
    try:
        c.start()
        initialize(c.target, c.admin_url())
        migrate(c.target, "app")
        print("PASS 012 fresh-to-head catalog parity")
    finally:
        c.close()


if __name__ == "__main__":
    main()
