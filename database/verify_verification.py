"""011 acceptance uses only harness-created PostgreSQL; never developer targets."""

import json
import secrets
import sys
import tempfile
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
    from src.accounts import AccountStore, digest
    from src.apis.accounts import Registration

    with tempfile.TemporaryDirectory(prefix="xs011-db-") as folder:
        profile = Path(folder) / "auth.json"
        target = cluster.target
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

        def account():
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
            return key

        def clear(key=None):
            with cluster.admin() as c:
                if key:
                    c.execute(
                        "DELETE FROM app.owner_send_events WHERE email_key=%s", (key,)
                    )
                else:
                    c.execute("DELETE FROM app.owner_send_events")

        def issue(key, token=None, ip="192.0.2.1"):
            token = token or secrets.token_urlsafe(32)
            return token, store.request_verification(key, ip, token)

        key = account()
        token, recipient = issue(key)
        assert recipient == key
        assert issue(key)[1] is None
        with cluster.admin() as c:
            row = c.execute(
                "SELECT secret_digest,expires_at-created_at FROM "
                "app.account_tokens WHERE secret_digest=%s",
                (digest(token),),
            ).fetchone()
            assert row and abs(row[1].total_seconds() - 86400) < 1
        clear(key)
        new, recipient = issue(key)
        assert recipient == key and not store.confirm_verification(token)
        assert store.confirm_verification(new) and not store.confirm_verification(new)
        clear(key)
        assert issue(key)[1] is None
        with cluster.admin() as c:
            u = c.execute(
                "SELECT id,credential_version FROM app.users WHERE email_key=%s", (key,)
            ).fetchone()
            assert u[1] == 1
            assert (
                c.execute(
                    "SELECT count(*) FROM app.owner_sessions WHERE user_id=%s", (u[0],)
                ).fetchone()[0]
                == 0
            )
        passed(
            "011 digest-only 24h issuance, cooldown, replacement, "
            "single-use confirmation and no session/credential change"
        )
        for kind in ("expired", "wrong-purpose", "disabled", "verified"):
            clear()
            key = account()
            token, _ = issue(key)
            with cluster.admin() as c:
                if kind == "expired":
                    c.execute(
                        "UPDATE app.account_tokens SET created_at=now()-interval '2 "
                        "days',expires_at=now()-interval '1 second' WHERE "
                        "secret_digest=%s",
                        (digest(token),),
                    )
                elif kind == "wrong-purpose":
                    c.execute(
                        "UPDATE app.account_tokens SET purpose='reset_password' WHERE"
                        " secret_digest=%s",
                        (digest(token),),
                    )
                else:
                    column = "disabled_at" if kind == "disabled" else "verified_at"
                    c.execute(
                        f"UPDATE app.users SET {column}=clock_timestamp() "
                        "WHERE email_key=%s",
                        (key,),
                    )
            assert not store.confirm_verification(token)
        assert not store.confirm_verification(secrets.token_urlsafe(32))
        passed(
            "011 expired, unknown, wrong-purpose, disabled and "
            "already-verified tokens rejected"
        )
        clear()
        key = account()
        token, _ = issue(key)
        with cluster.admin() as c:
            c.execute(
                "CREATE FUNCTION app.test_verify_fail() RETURNS trigger "
                "LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected'; END"
                " $$"
            )
            c.execute(
                "CREATE TRIGGER test_verify_fail BEFORE UPDATE OF verified_at"
                " ON app.users FOR EACH ROW EXECUTE FUNCTION "
                "app.test_verify_fail()"
            )
        try:
            try:
                store.confirm_verification(token)
            except Exception:
                pass
            else:
                raise AssertionError("failure did not run")
            with cluster.admin() as c:
                assert (
                    c.execute(
                        "SELECT consumed_at FROM app.account_tokens WHERE "
                        "secret_digest=%s",
                        (digest(token),),
                    ).fetchone()[0]
                    is None
                )
        finally:
            with cluster.admin() as c:
                c.execute("DROP TRIGGER test_verify_fail ON app.users")
                c.execute("DROP FUNCTION app.test_verify_fail()")

        def confirm(_):
            other = AccountStore(profile)
            try:
                return other.confirm_verification(token)
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=4) as pool:
            assert sum(pool.map(confirm, range(4))) == 1
        clear()
        key = account()
        token, _ = issue(key)
        clear(key)

        def race(operation):
            other = AccountStore(profile)
            try:
                return (
                    other.confirm_verification(token)
                    if operation == "confirm"
                    else other.request_verification(key, "192.0.2.1", "n" * 43)
                )
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            confirmed, recipient = list(pool.map(race, ["confirm", "send"]))
        if confirmed:
            assert recipient is None
        else:
            assert recipient == key and store.confirm_verification("n" * 43)
        passed(
            "011 rollback, simultaneous consume and resend/confirmation "
            "serialization across independent connections"
        )
        clear()
        key = account()

        def send(_):
            other = AccountStore(profile)
            try:
                return other.request_verification(
                    key, "192.0.2.1", secrets.token_urlsafe(32)
                )
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=6) as pool:
            assert sum(v is not None for v in pool.map(send, range(6))) == 1
        # Move history with admin-only fixture clock control.
        for _ in range(4):
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.owner_send_events SET "
                    "created_at=created_at-interval '61 seconds' WHERE "
                    "email_key=%s",
                    (key,),
                )
            assert issue(key, ip="192.0.2.2")[1] == key
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.owner_send_events SET "
                "created_at=created_at-interval '61 seconds' WHERE "
                "email_key=%s",
                (key,),
            )
        restarted = AccountStore(profile)
        assert (
            restarted.request_verification(key, "192.0.2.3", secrets.token_urlsafe(32))
            is None
        )
        restarted.close()
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT count(*) FROM app.owner_send_events WHERE email_key=%s",
                    (key,),
                ).fetchone()[0]
                == 5
            )
            c.execute(
                "UPDATE app.owner_send_events SET created_at=now()-interval "
                "'1 hour' WHERE email_key=%s",
                (key,),
            )
        assert issue(key)[1] == key
        clear()
        for i in range(5):
            assert issue(f"unknown{i}@example.test")[1] is None
        key = account()
        assert issue(key)[1] is None
        clear()
        assert issue(key)[1] == key
        passed(
            "011 durable cooldown, five-per-hour email/IP caps, "
            "unknown-account admission and store-restart persistence"
        )
        clear()

        def unknown_send(i):
            other = AccountStore(profile)
            try:
                return other.request_verification(
                    f"parallel{i}@example.test",
                    "198.51.100.20",
                    secrets.token_urlsafe(32),
                )
            finally:
                other.close()

        with ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(unknown_send, range(8)))
        with cluster.admin() as c:
            assert (
                c.execute("SELECT count(*) FROM app.owner_send_events").fetchone()[0]
                == 5
            )
        clear()
        boundary = account()
        assert issue(boundary)[1] == boundary
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.owner_send_events SET created_at=now()-interval "
                "'59 seconds'"
            )
        assert issue(boundary)[1] is None
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.owner_send_events SET created_at=now()-interval "
                "'60 seconds'"
            )
        assert issue(boundary)[1] == boundary
        passed("011 parallel shared-IP admission and 59/60-second cooldown boundary")
        engine = create_engine(target.url("auth"), hide_parameters=True)
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_auth")
            for sql in (
                "SELECT * FROM app.owner_send_events",
                "SELECT * FROM app.account_tokens",
                "UPDATE app.users SET verified_at=now()",
                "SET LOCAL ROLE xs_gate",
                "CREATE TABLE app.bad(id int)",
                "SELECT * FROM workflow.jobs",
                "SELECT * FROM evaluation.labels",
            ):
                assert_error(c, sql)
        engine.dispose()
        with cluster.admin() as c:
            uid, org = c.execute(
                "SELECT u.id,m.organization_id FROM app.users u JOIN "
                "app.memberships m ON m.user_id=u.id WHERE u.email_key=%s",
                (key,),
            ).fetchone()
        engine = create_engine(target.url("app"), hide_parameters=True)
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text("SELECT set_config('xsyncrai.user_id',:u,true)"), {"u": str(uid)}
            )
            assert not c.scalar(text("SELECT app.member_access(:o)"), {"o": org})
            assert_error(
                c, "SELECT app.confirm_verification(decode(repeat('00',32),'hex'))"
            )
        engine.dispose()
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.owner_send_events SET created_at=now()-interval '2 hours'"
            )
        assert store.cleanup_verification() >= 1
        store.close()
        passed(
            "011 restricted real-login grants, unverified organization "
            "denial and bounded cleanup"
        )


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0003"})
        migrate(cluster.target, "app")
        command.downgrade(configuration(cluster.target, "app"), "app_0003")
        migrate(cluster.target, "app")
        print("PASS 011 explicit upgrade/downgrade/re-upgrade catalog parity")
        run(cluster, lambda message: print("PASS " + message))
    finally:
        cluster.close()
        print("Removed harness-owned PostgreSQL")
    fresh = DisposableCluster()
    try:
        fresh.start()
        initialize(fresh.target, fresh.admin_url())
        migrate(fresh.target, "app")
        print("PASS 011 fresh-to-head and repeated migration catalog parity")
    finally:
        fresh.close()


if __name__ == "__main__":
    main()
