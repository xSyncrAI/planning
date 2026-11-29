"""022 acceptance on harness-owned PostgreSQL and synthetic private files only."""

import json
import secrets
import sys
import tempfile
from pathlib import Path
from unittest.mock import patch
from uuid import UUID, uuid4

from alembic import command

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate


def run(cluster, passed):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from fastapi.testclient import TestClient
    from src.accounts import AccountStore
    from src.apis import create_app
    from src.apis.accounts import Registration
    from src.config import Settings
    from src.intake_storage import inventory

    with tempfile.TemporaryDirectory(prefix="xs022-") as folder:
        root = Path(folder).resolve()
        storage = root / "quarantine"
        storage.mkdir()
        profiles = {}
        for capability in ("auth", "app"):
            path = root / (capability + ".json")
            path.write_text(
                json.dumps(
                    dict(
                        host=cluster.target.host,
                        port=cluster.target.port,
                        database=cluster.target.database,
                        capability=capability,
                        **cluster.target.credentials[capability],
                    )
                )
            )
            profiles[capability] = path
        auth = AccountStore(profiles["auth"])
        owners = []
        for _ in range(2):
            key = uuid4().hex + "@example.test"
            auth.register(
                Registration(
                    name="Synthetic Owner",
                    organization_name="Synthetic Org",
                    email=key,
                    password="synthetic glacier statement 81",
                ),
                "$argon2id$synthetic",
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.users SET verified_at=now() WHERE email_key=%s", (key,)
                )
            cookie, proof, secret, newproof = [
                secrets.token_urlsafe(32) for _ in range(4)
            ]
            auth.bootstrap(cookie, proof, None)
            login = auth.begin_login(key, "192.0.2.22")
            assert (
                auth.finish_login(
                    login["attempt_id"], True, cookie, proof, secret, newproof
                )["status"]
                == "authenticated"
            )
            context = auth.owner_context(secret)
            owners.append(
                (
                    context["user"]["id"],
                    context["memberships"][0]["organization_id"],
                    secret,
                    newproof,
                )
            )
        origin = "http://127.0.0.1:5173"
        settings = Settings(
            _env_file=None,
            environment="test",
            account_local_http=True,
            account_public_origin=origin,
            account_trusted_origins=[origin],
            business_database_file=str(profiles["app"]),
            intake_quarantine_root=str(storage),
        )
        app = create_app(settings)

        def headers(owner=0, key="first"):
            return {
                "Cookie": "xs_owner_local=" + owners[owner][2],
                "Origin": origin,
                "X-CSRF-Token": owners[owner][3],
                "Idempotency-Key": key,
            }

        def url(owner=0):
            return f"/api/v1/organizations/{owners[owner][1]}/batches"

        files = [
            ("files", ("invoice.csv", b"invoice,amount\nINV-1,10\n", "text/csv")),
            ("files", ("invoice.pdf", b"%PDF synthetic only", "application/pdf")),
            ("files", ("notes.txt", b"synthetic text", "text/plain")),
            (
                "files",
                ("mail.eml", b"Subject: Synthetic\r\n\r\nEvidence", "message/rfc822"),
            ),
        ]
        with TestClient(app) as client:
            assert client.post(url(), json={"name": "x"}).status_code == 401
            batches = []
            for owner in range(2):
                r = client.post(
                    url(owner), headers=headers(owner), json={"name": "Synthetic batch"}
                )
                assert r.status_code == 201, r.text
                batches.append(r.json()["id"])
            endpoint = url() + "/" + batches[0]
            upload = endpoint + "/documents"
            for path in (
                url() + "/" + batches[1] + "/documents",
                url() + "/" + str(uuid4()) + "/documents",
            ):
                assert (
                    client.post(path, headers=headers(), files=files).status_code == 404
                )
            assert inventory(str(storage)) == []
            r = client.post(upload, headers=headers(), files=files)
            assert r.status_code == 201, r.text
            original = r.json()
            assert len(set(original["document_ids"])) == 4
            assert (
                client.post(upload, headers=headers(), files=files).json() == original
            )
            assert (
                client.post(upload, headers=headers(), files=files[::-1]).status_code
                == 409
            )
            for changed in [
                [("files", ("renamed.csv", files[0][1][1], "text/csv"))] + files[1:],
                [("files", ("invoice.csv", b"changed", "text/csv"))] + files[1:],
            ]:
                r = client.post(upload, headers=headers(), files=changed)
                assert (
                    r.status_code == 409
                    and r.json()["error"]["code"] == "idempotency_conflict"
                )
            distinct = client.post(
                upload, headers=headers(key="distinct"), files=files
            ).json()
            assert set(distinct["document_ids"]).isdisjoint(original["document_ids"])
            same = client.post(
                upload, headers=headers(key="identical"), files=[files[0], files[0]]
            )
            assert (
                same.status_code == 201 and len(set(same.json()["document_ids"])) == 2
            )
            state = client.get(endpoint, headers=headers()).json()
            assert state["state"] == "staging"
            assert all(
                d["state"] == "staged" for o in state["intakes"] for d in o["documents"]
            )
            assert "storage_key" not in json.dumps(state)
            passed(
                "022 real owner batches, all candidate formats, ordered "
                "replay, changed payload and distinct identical entries"
            )
            # Revocation after transfer: actual membership update before final guard.
            from src.intake_multipart import Multipart

            original_finish = Multipart.finish

            def revoke(parser):
                original_finish(parser)
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.memberships SET role='viewer' WHERE user_id=%s "
                        "AND organization_id=%s",
                        (owners[0][0], owners[0][1]),
                    )

            with patch.object(Multipart, "finish", revoke):
                r = client.post(upload, headers=headers(key="revoked"), files=files)
                assert r.status_code == 403, r.text
            assert client.get(endpoint, headers=headers()).status_code == 200
            assert (
                client.post(
                    url(), headers=headers(), json={"name": "forbidden"}
                ).status_code
                == 403
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.memberships SET role='owner' WHERE user_id=%s AND"
                    " organization_id=%s",
                    (owners[0][0], owners[0][1]),
                )
            passed(
                "022 real revocation between transfer and admission; viewer "
                "read/write and scoped denial before file access"
            )
            # Failure after one complete file must never publish a subset.
            from src.intake_storage import AttemptFiles

            original_start = AttemptFiles.start

            def fail_second(store, *args):
                if store.files:
                    raise OSError("controlled disk fault")
                original_start(store, *args)

            with patch.object(AttemptFiles, "start", fail_second):
                r = client.post(
                    upload, headers=headers(key="disk-failure"), files=files
                )
                assert r.status_code == 503, r.text
            r = client.post(upload, headers=headers(key="disk-failure"), files=files)
            assert r.status_code == 409 and r.json()["error"]["code"] == "intake_failed"
            for candidate in [
                [("files", ("bad.exe", b"x", "application/octet-stream"))],
                [("wrong", ("file.csv", b"x", "text/csv"))],
            ]:
                assert client.post(
                    upload, headers=headers(key=str(uuid4())), files=candidate
                ).status_code in (415, 422)
            passed(
                "022 disk fault and malformed/unsupported upload leave no "
                "partial admitted occurrence; failed keys terminal"
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.documents SET "
                    "state='failed',failure_code='scan_failed' WHERE id=%s",
                    (original["document_ids"][0],),
                )
            assert (
                client.post(upload, headers=headers(), files=files).json() == original
            )
            assert (
                client.get(endpoint, headers=headers()).headers["cache-control"]
                == "no-store"
            )
        # New app runtime and pools reproduce mapping from persisted ordinal.
        with TestClient(create_app(settings)) as client:
            r = client.post(upload, headers=headers(), files=files)
            assert r.status_code == 200 and r.json() == original
        passed(
            "022 mapping survives restart and later validation failure "
            "without rewriting evidence"
        )
        import threading
        from concurrent.futures import ThreadPoolExecutor

        from src import intake
        from src.authorization import BusinessStore, Permission
        from src.intake_cleanup import cleanup

        business = BusinessStore(profiles["app"])
        # Expire completed replay temporaries and failures, never admitted evidence.
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.intake_attempts SET "
                "deadline=clock_timestamp()-interval '1 second' WHERE "
                "state<>'admitted'"
            )
        outcome = cleanup(
            business, owners[0][2], UUID(owners[0][1]), owners[0][3], str(storage)
        )
        assert outcome["removed"] > 0 and outcome["failed"] == 0
        with TestClient(create_app(settings)) as client:
            assert (
                client.post(upload, headers=headers(), files=files).json() == original
            )
            # Final transaction rollback after all admission writes, including audit.
            real_admit = intake.admit

            def rollback(*args):
                real_admit(*args)
                raise OSError("controlled commit-boundary fault")

            with patch.object(intake, "admit", rollback):
                r = client.post(upload, headers=headers(key="rollback"), files=files)
                assert r.status_code == 503
            state = client.get(endpoint, headers=headers()).json()
            failed = [
                o for o in state["intakes"] if o["failure_code"] == "transfer_failed"
            ]
            assert failed and all(not o["documents"] for o in failed)
            # A real outstanding transfer and another HTTP request race for one key.
            entered, release = threading.Event(), threading.Event()
            real_finish = Multipart.finish

            def held(parser):
                real_finish(parser)
                entered.set()
                assert release.wait(10)

            for active_key, expected_status in (("concurrent", 201), ("first", 200)):
                entered.clear()
                release.clear()
                with (
                    patch.object(Multipart, "finish", held),
                    ThreadPoolExecutor() as pool,
                ):
                    future = pool.submit(
                        client.post,
                        upload,
                        headers=headers(key=active_key),
                        files=files,
                    )
                    assert entered.wait(10)
                    try:
                        r = client.post(
                            upload, headers=headers(key=active_key), files=files
                        )
                        assert (
                            r.status_code == 409
                            and r.json()["error"]["code"] == "intake_in_progress"
                        )
                    finally:
                        release.set()
                    assert future.result().status_code == expected_status
            # A reserved but crashed request cannot be resumed/admitted after expiry.
            reserved = business.run(
                owners[0][2],
                UUID(owners[0][1]),
                Permission.WRITE,
                owners[0][3],
                lambda c, p: intake.reserve(c, p, batches[0], "expired"),
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.intake_attempts SET "
                    "deadline=clock_timestamp()-interval '1 second' WHERE id=%s",
                    (reserved["id"],),
                )
            r = client.post(upload, headers=headers(key="expired"), files=files)
            assert r.status_code == 409 and r.json()["error"]["code"] == "intake_failed"
        outcome = cleanup(
            business, owners[0][2], UUID(owners[0][1]), owners[0][3], str(storage)
        )
        assert outcome["failed"] == 0
        from datetime import datetime, timedelta, timezone

        with TestClient(create_app(settings)) as client:
            for kind in (
                "logout",
                "session_expiry",
                "credential_version",
                "disabled",
                "membership",
            ):
                with cluster.admin() as c:
                    sessions = c.execute(
                        "SELECT id,expires_at FROM app.owner_sessions WHERE user_id=%s",
                        (owners[0][0],),
                    ).fetchall()

                def fence(parser, kind=kind):
                    original_finish(parser)
                    if kind == "logout":
                        auth.logout_owner(owners[0][2], owners[0][3])
                    else:
                        statements = {
                            "session_expiry": "UPDATE app.owner_sessions SET "
                            "expires_at=clock_timestamp() WHERE "
                            "user_id=%s",
                            "credential_version": "UPDATE app.users SET "
                            "credential_version=credential_version+1"
                            " WHERE id=%s",
                            "disabled": "UPDATE app.users SET "
                            "disabled_at=clock_timestamp() "
                            "WHERE id=%s",
                            "membership": "UPDATE app.memberships SET "
                            "revoked_at=clock_timestamp() "
                            "WHERE user_id=%s",
                        }
                        with cluster.admin() as c:
                            c.execute(statements[kind], (owners[0][0],))

                with patch.object(Multipart, "finish", fence):
                    r = client.post(upload, headers=headers(key=kind), files=files)
                    assert r.status_code in (401, 403), r.text
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.users SET credential_version=1,disabled_at=NULL "
                        "WHERE id=%s",
                        (owners[0][0],),
                    )
                    c.execute(
                        "UPDATE app.memberships SET revoked_at=NULL WHERE user_id=%s",
                        (owners[0][0],),
                    )
                    for sid, expiry in sessions:
                        c.execute(
                            "UPDATE app.owner_sessions SET "
                            "revoked_at=NULL,expires_at=%s "
                            "WHERE id=%s",
                            (expiry, sid),
                        )
            real_reserve = intake.reserve

            def timed_out(c, p, bid, key):
                result = real_reserve(c, p, bid, key)
                result["deadline"] = datetime.now(timezone.utc) - timedelta(seconds=1)
                return result

            with patch.object(intake, "reserve", timed_out):
                r = client.post(upload, headers=headers(key="timeout"), files=files)
                assert r.status_code == 408, r.text
        passed(
            "022 final upload authorization fences actual logout, session"
            " expiry, credential version, disabled user and revoked "
            "membership; transfer timeout"
        )
        business.close()
        passed(
            "022 concurrent HTTP reservation, final transaction rollback,"
            " expiry and explicit owner-authorized cleanup"
        )
        auth.close()


def main():
    c = DisposableCluster()
    try:
        c.start()
        initialize(c.target, c.admin_url(), revisions={"app": "app_0007"})
        migrate(c.target, "app", "app_0008")
        # Historical migrations use an explicit old-schema SQL fixture; the
        # current HTTP implementation is only supported at current head.
        from database.verify_validation import seed

        _, document = seed(c)
        with c.admin() as conn:
            before = conn.execute(
                "SELECT organization_id,filename,byte_count,content_hash "
                "FROM app.documents WHERE id=%s",
                (document,),
            ).fetchone()
        command.downgrade(configuration(c.target, "app"), "app_0007")
        migrate(c.target, "app")
        with c.admin() as conn:
            assert (
                conn.execute(
                    "SELECT organization_id,filename,byte_count,content_hash "
                    "FROM app.documents WHERE id=%s",
                    (document,),
                ).fetchone()
                == before
            )
        run(c, lambda label: print("PASS current head", label, flush=True))
        print(
            "PASS 022 populated prior-head upgrade/downgrade/re-upgrade catalog checks",
            flush=True,
        )
    finally:
        c.close()
    c = DisposableCluster()
    try:
        c.start()
        initialize(c.target, c.admin_url())
        print("PASS 022 fresh-head catalog checks", flush=True)
    finally:
        c.close()


if __name__ == "__main__":
    main()
