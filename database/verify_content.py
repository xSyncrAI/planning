"""025 real owner sessions/RLS/private reads on disposable PostgreSQL only."""

import hashlib
import json
import secrets
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing, contextmanager
from pathlib import Path
from uuid import uuid4

from database.cluster import DisposableCluster
from database.manage import initialize, migrate
from database.verify_validation import seed


def run(cluster):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from fastapi.testclient import TestClient
    from sqlalchemy import text
    from sqlalchemy.exc import OperationalError
    from src import evidence_content
    from src.accounts import AccountStore
    from src.apis import create_app
    from src.apis.accounts import Registration
    from src.config import Settings
    from src.intake_storage import AttemptFiles, remove_attempt

    with tempfile.TemporaryDirectory(prefix="xs025-") as folder:
        root = Path(folder).resolve()
        profiles = {}
        for cap in ("auth", "app"):
            path = root / (cap + ".json")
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
            profiles[cap] = path
        auth = AccountStore(profiles["auth"])
        key = uuid4().hex + "@example.test"
        auth.register(
            Registration(
                name="Synthetic Owner",
                organization_name="Synthetic Org",
                email=key,
                password="synthetic content glacier 81",
            ),
            "$argon2id$synthetic",
        )
        with cluster.admin() as c:
            uid = c.execute(
                "UPDATE app.users SET verified_at=now() WHERE email_key=%s "
                "RETURNING id",
                (key,),
            ).fetchone()[0]
        cookie, proof, secret, newproof = [secrets.token_urlsafe(32) for _ in range(4)]
        auth.bootstrap(cookie, proof, None)
        attempt = auth.begin_login(key, "192.0.2.25")
        assert (
            auth.finish_login(
                attempt["attempt_id"], True, cookie, proof, secret, newproof
            )["status"]
            == "authenticated"
        )
        org, doc = seed(cluster, document_state="validated")
        other_org, other_doc = seed(cluster, document_state="validated")
        attempt_id = str(uuid4())
        payload = b"Synthetic <script>inert</script> evidence"
        with closing(AttemptFiles(str(root), attempt_id)) as files:
            files.start("source.txt", "text/plain")
            files.write(payload)
            files.end()
            item = files.files[0]
        storage = f"owner-intake/v1/{attempt_id}/{item['id']}"
        digest = hashlib.sha256(payload).hexdigest()
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO app.memberships(id,organization_id,user_id,role) "
                "VALUES(%s,%s,%s,'owner')",
                (uuid4(), org, uid),
            )
            c.execute(
                "INSERT INTO app.documents(id,organization_id,occurrence_id,"
                "storage_key,filename,byte_count,content_hash,state,submitted_ordinal) "
                "SELECT %s,organization_id,occurrence_id,%s,'source.txt',%s,%s,"
                "'validated',1 FROM app.documents WHERE id=%s",
                (item["id"], storage, len(payload), digest, doc),
            )
            doc = item["id"]
            c.execute(
                "INSERT INTO "
                "app.document_validations(document_id,organization_id,state,"
                "detected_profile,validated_hash) "
                "VALUES(%s,%s,'succeeded','txt',%s)",
                (doc, org, digest),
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
        url = f"/api/v1/organizations/{org}/documents/{doc}/content"
        with TestClient(app) as client:
            assert client.get(url).status_code == 401
            client.cookies.set("xs_owner_local", secret)
            for role in ("owner", "reviewer", "viewer"):
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.memberships SET role=%s "
                        "WHERE organization_id=%s AND "
                        "user_id=%s",
                        (role, org, uid),
                    )
                response = client.get(url)
                assert response.status_code == 200, (
                    response.status_code,
                    response.text,
                )
                assert response.content == payload
                assert response.headers["content-type"] == "text/plain; charset=utf-8"
            print(
                "PASS real sessions, restricted application SELECT/RLS, all three "
                "read roles and exact bytes",
                flush=True,
            )
            store = app.state.content.get_store()
            with store.engine.connect(), store.engine.connect():
                started = time.monotonic()
                assert client.get(url).status_code == 503
                assert time.monotonic() - started < 7
            assert client.get(url).content == payload
            with cluster.admin() as lock:
                lock.execute("BEGIN")
                lock.execute(
                    "SELECT id FROM app.memberships "
                    "WHERE organization_id=%s AND user_id=%s FOR UPDATE",
                    (org, uid),
                )
                budget = evidence_content.PREPARATION_SECONDS
                evidence_content.PREPARATION_SECONDS = 0.1
                try:
                    started = time.monotonic()
                    assert client.get(url).status_code == 503
                    assert time.monotonic() - started < 2
                finally:
                    evidence_content.PREPARATION_SECONDS = budget
                    lock.execute("ROLLBACK")
            assert client.get(url).content == payload
            print("PASS pool saturation, authority deadline and recovery", flush=True)
            prefix = f"/api/v1/organizations/{org}/documents/"
            foreign = client.get(prefix + str(other_doc) + "/content")
            missing = client.get(prefix + str(uuid4()) + "/content")
            assert foreign.status_code == missing.status_code == 404
            assert (
                foreign.json()["error"]["code"]
                == missing.json()["error"]["code"]
                == "not_found"
            )
            assert (
                client.get(
                    f"/api/v1/organizations/{other_org}/documents/{other_doc}/content"
                ).status_code
                == 403
            )
            for state in ("staged", "quarantined", "failed"):
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.documents SET state=%s WHERE id=%s", (state, doc)
                    )
                assert client.get(url).status_code == 409
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.documents SET state='validated' WHERE id=%s", (doc,)
                )
            print(
                "PASS foreign/missing scope denial and unfinished/unsafe evidence gate",
                flush=True,
            )
            path = root / storage
            path.write_bytes(b"x" * len(payload))
            assert client.get(url).status_code == 503
            path.unlink()
            assert client.get(url).status_code == 503
            path.symlink_to(root / "app.json")
            assert client.get(url).status_code == 503
            path.unlink()
            path.write_bytes(payload)
            print(
                "PASS changed, missing and symlink storage returns safe failure "
                "before content",
                flush=True,
            )
            original = evidence_content.validated_reader
            entered = threading.Event()
            resume = threading.Event()

            @contextmanager
            def blocked(*args):
                with original(*args) as stream:
                    entered.set()
                    assert resume.wait(10)
                    yield stream

            evidence_content.validated_reader = blocked
            try:
                with ThreadPoolExecutor(2) as pool:
                    download = pool.submit(client.get, url)
                    assert entered.wait(10)
                    try:
                        remove_attempt(str(root), attempt_id)
                    except BlockingIOError:
                        pass
                    else:
                        raise AssertionError("reset removed live reader")

                    def revoke():
                        with cluster.admin() as c:
                            c.execute(
                                "UPDATE app.memberships SET revoked_at=now() WHERE "
                                "organization_id=%s AND user_id=%s",
                                (org, uid),
                            )

                    revoked = pool.submit(revoke)
                    time.sleep(0.15)
                    assert not revoked.done()
                    resume.set()
                    assert download.result(10).content == payload
                    revoked.result(10)
                assert client.get(url).status_code == 403
                remove_attempt(str(root), attempt_id)
            finally:
                resume.set()
                evidence_content.validated_reader = original
            print(
                "PASS revocation serializes with preparation, subsequent access "
                "denies, reset excludes live reader and succeeds after release",
                flush=True,
            )
            store = app.state.content.get_store()
            with store.engine.connect() as c:
                raw = c.connection.driver_connection
                raw.io_timeout = 0.05
                try:
                    c.execute(text("SELECT pg_sleep(2)"))
                except OperationalError:
                    assert raw.closed
                else:
                    raise AssertionError("unbounded database I/O")
            with store.engine.connect() as c:
                assert c.scalar(text("SELECT 1")) == 1
                assert c.connection.driver_connection.deadline is None
            print(
                "PASS bounded content database client I/O and pool recovery", flush=True
            )
        auth.close()


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url())
        migrate(cluster.target, "app")
        run(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
