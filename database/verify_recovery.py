"""014 recovery acceptance; exclusively harness-created PostgreSQL targets."""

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

    with tempfile.TemporaryDirectory(prefix="xs014-db-") as folder:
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

        def context():
            cookie, proof = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            store.bootstrap(cookie, proof, None)
            return False, cookie, proof

        browser = context()
        old_hash = "$argon2id$synthetic-old-hash"
        new_hash = "$argon2id$synthetic-new-hash"

        def account(verified=True):
            key = uuid4().hex + "@example.test"
            store.register(
                Registration(
                    name="Owner",
                    organization_name="Org",
                    email=key,
                    password="synthetic glacier network 81",
                ),
                old_hash,
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.users SET verified_at=CASE WHEN %s THEN "
                    "now() ELSE NULL END WHERE email_key=%s",
                    (verified, key),
                )
            return key

        def clear():
            with cluster.admin() as c:
                c.execute("DELETE FROM app.recovery_send_events")
                c.execute("DELETE FROM app.recovery_attempts")

        def issue(key, ip="192.0.2.1", ctx=browser):
            token = secrets.token_urlsafe(32)
            return token, store.request_recovery(key, ip, token, *ctx)

        def begin(token, ip="192.0.2.1", ctx=browser):
            return store.begin_recovery(token, ip, *ctx)

        def finish(token, ctx=browser):
            return store.finish_recovery(
                begin(token, ctx=ctx)["attempt_id"], new_hash, *ctx
            )

        def session(key):
            ctx = context()
            a = store.begin_login(key, "203.0.113.1")
            s, p = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
            result = store.finish_login(a["attempt_id"], True, ctx[1], ctx[2], s, p)
            assert result["status"] == "authenticated"
            return s, p

        def snapshot(key):
            with cluster.admin() as c:
                return c.execute(
                    "SELECT "
                    "u.id,u.verified_at,u.disabled_at,u.display_name,u.credential"
                    "_version,c.password_hash,c.version,m.organization_id,m.role,"
                    "m.revoked_at FROM app.users u JOIN "
                    "app.user_credentials c ON c.user_id=u.id JOIN "
                    "app.memberships m ON m.user_id=u.id WHERE u.email_key=%s",
                    (key,),
                ).fetchone()

        clear()
        key = account()
        before = snapshot(key)
        s, p = session(key)
        s2, p2 = session(key)
        # Verification purpose is independent, even for an already verified fixture.
        verification = secrets.token_urlsafe(32)
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO "
                "app.account_tokens(id,user_id,purpose,secret_digest,expires_"
                "at) VALUES(%s,%s,'verify_email',%s,now()+interval '1 day')",
                (uuid4(), before[0], digest(verification)),
            )
        token, recipient = issue(key)
        assert recipient == key
        assert store.owner_context(s) and snapshot(key) == before
        with cluster.admin() as c:
            row = c.execute(
                "SELECT expires_at-created_at,secret_digest FROM "
                "app.account_tokens WHERE secret_digest=%s",
                (digest(token),),
            ).fetchone()
            assert abs(row[0].total_seconds() - 1800) < 1 and bytes(row[1]) == digest(
                token
            )
        assert issue(key)[1] is None
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.recovery_send_events SET "
                "created_at=now()-interval '61 seconds'"
            )
        replacement, recipient = issue(key)
        assert recipient == key
        assert finish(token) == "invalid_reset_token"
        pending_login = store.begin_login(key, "203.0.113.2")
        assert finish(replacement, ctx=(True, s, p)) == "password_reset"
        after = snapshot(key)
        assert after[:4] == before[:4] and after[7:] == before[7:]
        assert after[4:7] == (2, new_hash, 2)
        assert store.owner_context(s) is None and store.owner_context(s2) is None
        assert not store.valid_owner_proof(s, p)
        ctx = context()
        assert (
            store.finish_login(
                pending_login["attempt_id"],
                True,
                ctx[1],
                ctx[2],
                secrets.token_urlsafe(32),
                secrets.token_urlsafe(32),
            )["status"]
            == "unauthenticated"
        )
        assert finish(replacement) == "invalid_reset_token"
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT consumed_at FROM app.account_tokens WHERE secret_digest=%s",
                    (digest(verification),),
                ).fetchone()[0]
                is None
            )
        passed(
            "014 30-minute digests, resend replacement, preserved "
            "identity/verification, atomic versions/all-session revocation "
            "and stale-login fencing"
        )
        for kind in ["unknown", "expired", "wrong-purpose", "disabled", "pending"]:
            clear()
            key = account(kind != "pending")
            token, _ = issue(key)
            with cluster.admin() as c:
                if kind == "expired":
                    c.execute(
                        "UPDATE app.account_tokens SET "
                        "created_at=now()-interval '1 "
                        "hour',expires_at=now() WHERE secret_digest=%s",
                        (digest(token),),
                    )
                elif kind == "wrong-purpose":
                    c.execute(
                        "UPDATE app.account_tokens SET "
                        "purpose='verify_email' WHERE secret_digest=%s",
                        (digest(token),),
                    )
                elif kind == "disabled":
                    c.execute(
                        "UPDATE app.users SET disabled_at=now() WHERE email_key=%s",
                        (key,),
                    )
            actual = secrets.token_urlsafe(32) if kind == "unknown" else token
            assert finish(actual) == (
                "password_reset" if kind == "pending" else "invalid_reset_token"
            )
            if kind == "pending":
                assert snapshot(key)[1] is None
        clear()
        key = account()
        token, _ = issue(key)
        a = begin(token)
        before = snapshot(key)
        s, p = session(key)
        with cluster.admin() as c:
            c.execute(
                "CREATE FUNCTION app.test_reset_fail() RETURNS trigger "
                "LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected'; END $$"
            )
            c.execute(
                "CREATE TRIGGER test_reset_fail BEFORE UPDATE OF "
                "credential_version ON app.users FOR EACH ROW EXECUTE "
                "FUNCTION app.test_reset_fail()"
            )
        try:
            try:
                store.finish_recovery(a["attempt_id"], new_hash, *browser)
            except Exception:
                pass
            else:
                raise AssertionError("injected failure did not run")
            assert snapshot(key) == before and store.owner_context(s)
            with cluster.admin() as c:
                assert (
                    c.execute(
                        "SELECT consumed_at FROM app.account_tokens WHERE "
                        "secret_digest=%s",
                        (digest(token),),
                    ).fetchone()[0]
                    is None
                )
                assert not c.execute(
                    "SELECT failed FROM app.recovery_attempts WHERE id=%s",
                    (a["attempt_id"],),
                ).fetchone()[0]
        finally:
            with cluster.admin() as c:
                c.execute("DROP TRIGGER test_reset_fail ON app.users")
                c.execute("DROP FUNCTION app.test_reset_fail()")
        assert (
            store.finish_recovery(a["attempt_id"], new_hash, *browser)
            == "password_reset"
        )
        passed(
            "014 pending/disabled and invalid-purpose/expiry handling; "
            "injected reset failure rolls back "
            "hash/version/token/session/attempt together"
        )
        clear()
        key = account()
        token, _ = issue(key)

        def confirm(_):
            other = AccountStore(profile)
            try:
                a = other.begin_recovery(token, "198.51.100.1", *browser)
                return other.finish_recovery(a["attempt_id"], new_hash, *browser)
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(confirm, range(4)))
        assert results.count("password_reset") == 1
        clear()
        key = account()
        token, _ = issue(key)
        with cluster.admin() as c:
            c.execute("DELETE FROM app.recovery_send_events")

        def race(op):
            other = AccountStore(profile)
            try:
                if op == "reset":
                    return other.finish_recovery(
                        other.begin_recovery(token, "198.51.100.2", *browser)[
                            "attempt_id"
                        ],
                        new_hash,
                        *browser,
                    )
                return other.request_recovery(key, "198.51.100.3", "r" * 43, *browser)
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(race, ["reset", "send"]))
        assert (
            results[0] in ["password_reset", "invalid_reset_token"]
            and results[1] == key
        )
        assert finish("r" * 43) == "password_reset"
        # Race logout against reset without a session -> user lock inversion.
        clear()
        key = account()
        s, p = session(key)
        token, _ = issue(key)

        def end(op):
            other = AccountStore(profile)
            try:
                return (
                    other.logout_owner(s, p)
                    if op == "logout"
                    else other.finish_recovery(
                        other.begin_recovery(token, "198.51.100.4", *browser)[
                            "attempt_id"
                        ],
                        new_hash,
                        *browser,
                    )
                )
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(end, ["logout", "reset"]))
        assert (
            results[0] in ["logged_out", "unauthenticated"]
            and results[1] == "password_reset"
            and store.owner_context(s) is None
        )
        clear()
        key = account()
        token, _ = issue(key)
        login_browser = context()
        login_attempt = store.begin_login(key, "203.0.113.7")
        login_secret, login_proof = secrets.token_urlsafe(32), secrets.token_urlsafe(32)

        def race_login(op):
            other = AccountStore(profile)
            try:
                if op == "login":
                    return other.finish_login(
                        login_attempt["attempt_id"],
                        True,
                        login_browser[1],
                        login_browser[2],
                        login_secret,
                        login_proof,
                    )["status"]
                return other.finish_recovery(
                    other.begin_recovery(token, "198.51.100.7", *browser)["attempt_id"],
                    new_hash,
                    *browser,
                )
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(race_login, ["login", "reset"]))
        assert outcomes[0] in ["authenticated", "unauthenticated"]
        assert (
            outcomes[1] == "password_reset"
            and store.owner_context(login_secret) is None
        )
        passed(
            "014 concurrent one-use confirmation, resend/reset and "
            "logout/reset serialization across restricted connections"
        )
        clear()
        key = account()

        def same_email(i):
            other = AccountStore(profile)
            try:
                return other.request_recovery(
                    key, f"192.0.2.{i + 1}", secrets.token_urlsafe(32), *browser
                )
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=6) as pool:
            assert sum(v is not None for v in pool.map(same_email, range(6))) == 1
        clear()

        def send(i):
            other = AccountStore(profile)
            try:
                return other.request_recovery(
                    f"unknown{i}@example.test",
                    "198.51.100.20",
                    secrets.token_urlsafe(32),
                    *browser,
                )
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(send, range(8)))
        with cluster.admin() as c:
            assert (
                c.execute("SELECT count(*) FROM app.recovery_send_events").fetchone()[0]
                == 5
            )
        clear()
        key = account()
        assert issue(key)[1] == key
        for seconds, allowed in [(59, False), (60, True)]:
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.recovery_send_events SET "
                    "created_at=now()-(%s*interval '1 second')",
                    (seconds,),
                )
            assert (issue(key)[1] == key) == allowed
        for _ in range(3):
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.recovery_send_events SET "
                    "created_at=created_at-interval '61 seconds'"
                )
            assert issue(key)[1] == key
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.recovery_send_events SET "
                "created_at=created_at-interval '61 seconds'"
            )
        other = AccountStore(profile)
        try:
            assert (
                other.request_recovery(
                    key, "192.0.2.200", secrets.token_urlsafe(32), *browser
                )
                is None
            )
        finally:
            other.close()
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.recovery_send_events SET created_at=now()-interval '1 hour'"
            )
        assert issue(key)[1] == key
        clear()

        def admit(i):
            other = AccountStore(profile)
            try:
                return other.begin_recovery(
                    secrets.token_urlsafe(32), "198.51.100.21", *browser
                )
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=16) as pool:
            results = list(pool.map(admit, range(16)))
        assert sum("attempt_id" in r for r in results) == 10
        assert all(1 <= r["retry_after"] <= 900 for r in results if "retry_after" in r)
        other = AccountStore(profile)
        try:
            assert "retry_after" in other.begin_recovery(
                "u" * 43, "198.51.100.21", *browser
            )
        finally:
            other.close()
        abandoned = next(r for r in results if "attempt_id" in r)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.recovery_attempts SET "
                "admitted_at=now()-interval '15 minutes'"
            )
        assert (
            store.finish_recovery(abandoned["attempt_id"], new_hash, *browser)
            == "invalid_reset_token"
        )
        assert "attempt_id" in admit(50)
        clear()
        token = secrets.token_urlsafe(32)
        for i in range(10):
            assert "attempt_id" in begin(token, f"192.0.2.{i + 1}")
        assert "retry_after" in begin(token, "192.0.2.100")
        passed(
            "014 durable concurrent send/IP and token/IP confirmation caps, "
            "cooldown/hourly/window boundaries and independent-store persistence"
        )
        clear()
        key = account()
        token, _ = issue(key)
        a = begin(token)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.prelogin_csrf_contexts SET "
                "created_at=now()-interval '16 minutes',expires_at=now() "
                "WHERE cookie_digest=%s",
                (digest(browser[1]),),
            )
        assert store.finish_recovery(a["attempt_id"], new_hash, *browser) == "forbidden"
        browser = context()
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.recovery_attempts SET "
                "admitted_at=now()-interval '16 minutes'"
            )
            c.execute(
                "UPDATE app.recovery_send_events SET "
                "created_at=now()-interval '2 hours'"
            )
        assert store.cleanup_recovery() >= 2
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT consumed_at FROM app.account_tokens WHERE secret_digest=%s",
                    (digest(token),),
                ).fetchone()[0]
                is None
            )
        engine = create_engine(t.url("auth"), hide_parameters=True)
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_auth")
            for sql in [
                "SELECT * FROM app.recovery_attempts",
                "SELECT * FROM app.recovery_send_events",
                "UPDATE app.user_credentials SET version=2",
                "UPDATE app.users SET credential_version=2",
                "SET LOCAL ROLE xs_gate",
                "CREATE TABLE app.bad(id int)",
                "SELECT * FROM workflow.jobs",
                "SELECT * FROM evaluation.labels",
            ]:
                assert_error(c, sql)
        engine.dispose()
        store.close()
        passed(
            "014 expired browser context rejects finalization, bounded "
            "cleanup preserves live tokens and real runtime roles remain isolated"
        )


def main():
    c = DisposableCluster()
    try:
        c.start()
        initialize(c.target, c.admin_url(), revisions={"app": "app_0005"})
        uid, sid = uuid4(), uuid4()
        with c.admin() as db:
            db.execute(
                "INSERT INTO "
                "app.users(id,email_display,email_key,display_name,verified_at) "
                "VALUES(%s,'legacy014@example.test','legacy014@example.test',"
                "'Legacy',now())",
                (uid,),
            )
            db.execute(
                "INSERT INTO "
                "app.user_credentials(id,user_id,kind,password_hash,version) "
                "VALUES(%s,%s,'password','$argon2id$legacy',1)",
                (uuid4(), uid),
            )
            db.execute(
                "INSERT INTO "
                "app.owner_sessions(id,user_id,secret_digest,credential_versi"
                "on,expires_at,proof_digest) "
                "VALUES(%s,%s,%s,1,now()+interval '8 hours',%s)",
                (sid, uid, b"s" * 32, b"p" * 32),
            )
            db.execute(
                "INSERT INTO "
                "app.account_tokens(id,user_id,purpose,secret_digest,expires_at) "
                "VALUES(%s,%s,'reset_password',%s,now()+interval '30 minutes')",
                (uuid4(), uid, b"t" * 32),
            )
        migrate(c.target, "app")
        with c.admin() as db:
            assert db.execute(
                "SELECT revoked_at IS NULL FROM app.owner_sessions WHERE id=%s", (sid,)
            ).fetchone()[0]
            assert db.execute(
                "SELECT password_hash,version FROM app.user_credentials "
                "WHERE user_id=%s",
                (uid,),
            ).fetchone() == ("$argon2id$legacy", 1)
        run(c, lambda s: print("PASS " + s))
        with c.admin() as db:
            before = db.execute(
                "SELECT id,password_hash,version FROM app.user_credentials ORDER BY id"
            ).fetchall()
            sessions = db.execute(
                "SELECT id,revoked_at FROM app.owner_sessions ORDER BY id"
            ).fetchall()
        command.downgrade(configuration(c.target, "app"), "app_0005")
        migrate(c.target, "app")
        with c.admin() as db:
            assert (
                db.execute(
                    "SELECT id,password_hash,version FROM "
                    "app.user_credentials ORDER BY id"
                ).fetchall()
                == before
            )
            assert (
                db.execute(
                    "SELECT id,revoked_at FROM app.owner_sessions ORDER BY id"
                ).fetchall()
                == sessions
            )
            assert (
                db.execute(
                    "SELECT count(*) FROM app.account_tokens WHERE "
                    "purpose='reset_password' AND consumed_at IS NULL"
                ).fetchone()[0]
                == 0
            )
        print(
            "PASS 014 populated upgrade/downgrade/re-upgrade preserves "
            "credentials/sessions and retires outstanding reset links"
        )
    finally:
        c.close()
    c = DisposableCluster()
    try:
        c.start()
        initialize(c.target, c.admin_url())
        migrate(c.target, "app")
        print("PASS 014 fresh-to-head catalog parity")
    finally:
        c.close()


if __name__ == "__main__":
    main()
