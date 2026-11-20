"""028 real PostgreSQL/HTTP acceptance on a harness-owned disposable target."""

# Keep complete SQL statements readable for security review.
# ruff: noqa: E501

import base64
import json
import secrets
import sys
import tempfile
from datetime import timedelta
from pathlib import Path
from uuid import UUID, uuid4

from database.cluster import DisposableCluster
from database.manage import initialize


def run(cluster):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from fastapi.testclient import TestClient
    from src.accounts import digest
    from src.apis import create_app
    from src.config import Settings

    org, other = uuid4(), uuid4()
    users = {
        name: uuid4()
        for name in ("owner", "second_owner", "reviewer", "viewer", "foreign")
    }
    tokens = {name: secrets.token_urlsafe(32) for name in users}
    batch, foreign_batch, closed = uuid4(), uuid4(), uuid4()
    with cluster.admin() as c:
        for oid in (org, other):
            c.execute(
                "INSERT INTO app.organizations(id,name) VALUES(%s,'Synthetic 028')",
                (oid,),
            )
        for name, uid in users.items():
            email = uid.hex + "@example.test"
            c.execute(
                "INSERT INTO app.users(id,email_display,email_key,display_name,verified_at) VALUES(%s,%s,%s,'Synthetic',now())",
                (uid, email, email),
            )
            c.execute(
                "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,%s)",
                (
                    uuid4(),
                    other if name == "foreign" else org,
                    uid,
                    "owner" if name in {"owner", "second_owner", "foreign"} else name,
                ),
            )
            c.execute(
                "INSERT INTO app.user_credentials(id,user_id,kind,password_hash,version) VALUES(%s,%s,'password','synthetic',1)",
                (uuid4(), uid),
            )
            c.execute(
                "INSERT INTO app.owner_sessions(id,user_id,secret_digest,proof_digest,credential_version,expires_at) VALUES(%s,%s,%s,%s,1,now()+interval '1 hour')",
                (uuid4(), uid, digest(tokens[name]), digest(tokens[name])),
            )
        for bid, oid, uid, state in (
            (batch, org, users["owner"], "staging"),
            (foreign_batch, other, users["foreign"], "staging"),
            (closed, org, users["owner"], "ready"),
        ):
            c.execute(
                "INSERT INTO app.batches(id,organization_id,created_by,name,state) VALUES(%s,%s,%s,'Synthetic invitation',%s)",
                (bid, oid, uid, state),
            )
        assert not c.execute(
            "SELECT has_table_privilege('xs_app','app.upload_requests','INSERT')"
        ).fetchone()[0]
        for role in ("xs_client", "xs_auth", "xs_sync", "xs_workflow", "xs_evaluator"):
            assert not c.execute(
                "SELECT has_function_privilege(%s,'app.create_owner_upload_request(uuid,uuid,uuid,text,text,bytea,uuid)','EXECUTE')",
                (role,),
            ).fetchone()[0]

    def counts():
        with cluster.admin() as c:
            return tuple(
                c.execute(
                    "SELECT (SELECT count(*) FROM app.clients),(SELECT count(*) FROM app.upload_requests),(SELECT count(*) FROM app.audit_events WHERE event_type='upload_request_created')"
                ).fetchone()
            )

    with tempfile.TemporaryDirectory(prefix="xs028-") as folder:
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
        origin = "http://127.0.0.1:5173"
        app = create_app(
            Settings(
                _env_file=None,
                environment="test",
                account_local_http=True,
                account_public_origin=origin,
                account_trusted_origins=[origin],
                business_database_file=str(profile),
            )
        )
        path = f"/api/v1/organizations/{org}/upload-requests"
        payload = dict(
            batch_id=str(batch),
            client_name="Synthetic Client",
            destination_email="recipient@EXAMPLE.test",
        )
        with TestClient(app, raise_server_exceptions=False) as client:

            def actor(name):
                client.cookies.clear()
                client.cookies.set("xs_owner_local", tokens[name])
                return {"Origin": origin, "X-CSRF-Token": tokens[name]}

            assert client.get(path).status_code == 401
            headers = actor("owner")
            response = client.post(path, json=payload, headers=headers)
            assert response.status_code == 201, response.text
            created = response.json()
            rid, raw = UUID(created["id"]), created["invitation_token"]
            assert response.headers["cache-control"] == "no-store"
            assert created["destination_email"] == "recipient@example.test"
            with cluster.admin() as c:
                row = c.execute(
                    "SELECT organization_id,batch_id,client_id,created_by,destination_email,secret_digest,expires_at-created_at FROM app.upload_requests WHERE id=%s",
                    (rid,),
                ).fetchone()
                assert row[:2] == (org, batch) and row[3] == users["owner"]
                assert bytes(row[5]) == digest(raw) and row[6] == timedelta(hours=24)
                event = c.execute(
                    "SELECT e.metadata,x.request_id,x.client_id FROM app.audit_events e JOIN app.intake_event_context x ON x.event_id=e.id WHERE x.request_id=%s",
                    (rid,),
                ).fetchone()
                assert event[1:] == (rid, row[2])
                assert raw not in json.dumps(event[0]) and "email" not in json.dumps(
                    event[0]
                )
            for suffix in ("", "/" + str(rid)):
                response = client.get(path + suffix)
                assert response.status_code == 200
                assert raw not in response.text and "secret_digest" not in response.text
                assert "invitation_token" not in response.text

            # Foreign and missing IDs have the same response shape and no writes.
            before = counts()
            for bid in (foreign_batch, uuid4()):
                response = client.post(
                    path, json={**payload, "batch_id": str(bid)}, headers=headers
                )
                assert response.status_code == 404
                assert response.json()["error"]["code"] == "not_found"
            assert (
                client.post(
                    path, json={**payload, "batch_id": str(closed)}, headers=headers
                ).status_code
                == 409
            )
            assert counts() == before

            for name in ("second_owner", "reviewer", "viewer", "foreign"):
                h = actor(name)
                response = client.get(path + "/" + str(rid))
                assert response.status_code == (404 if name == "second_owner" else 403)
                if name == "second_owner":
                    assert client.get(path).json()["items"] == []
                else:
                    assert client.post(path, json=payload, headers=h).status_code == 403
            assert counts() == before

            headers = actor("owner")
            ids = {str(rid)}
            for _ in range(3):
                response = client.post(path, json=payload, headers=headers)
                assert response.status_code == 201
                ids.add(response.json()["id"])
            page = client.get(path + "?limit=2").json()
            assert len(page["items"]) == 2 and page["next_cursor"]
            page2 = client.get(
                path, params={"limit": 2, "cursor": page["next_cursor"]}
            ).json()
            assert {r["id"] for r in page["items"] + page2["items"]} == ids
            assert page2["next_cursor"] is None
            before = counts()
            for position in (0, 1):
                for invalid in (1, {}, [], None, True, 1.5):
                    last = ["2026-11-20T00:00:00+00:00", str(rid)]
                    last[position] = invalid
                    malformed = base64.urlsafe_b64encode(
                        json.dumps(
                            [
                                1,
                                [
                                    "upload-requests-v1",
                                    str(org),
                                    str(users["owner"]),
                                    None,
                                ],
                                None,
                                last,
                            ]
                        ).encode()
                    ).decode()
                    correlation = str(uuid4())
                    error = client.get(
                        path,
                        params={"cursor": malformed},
                        headers={"X-Correlation-ID": correlation},
                    )
                    assert error.status_code == 422, (
                        position,
                        invalid,
                        error.status_code,
                    )
                    assert error.json() == {
                        "error": {
                            "code": "invalid_intake",
                            "correlation_id": correlation,
                            "details": [],
                        }
                    }
                    assert error.headers["cache-control"] == "no-store"
                    assert error.headers["x-correlation-id"] == correlation
            assert counts() == before
            actor("second_owner")
            assert (
                client.get(path, params={"cursor": page["next_cursor"]}).status_code
                == 422
            )

            # Audit failure rolls back the client and invitation too.
            headers = actor("owner")
            with cluster.admin() as c:
                c.execute(
                    "CREATE FUNCTION app.test_028_audit_failure() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic audit failure'; END $$"
                )
                c.execute(
                    "CREATE TRIGGER test_028_audit_failure BEFORE INSERT ON app.audit_events FOR EACH ROW WHEN(NEW.event_type='upload_request_created') EXECUTE FUNCTION app.test_028_audit_failure()"
                )
            before = counts()
            try:
                response = client.post(path, json=payload, headers=headers)
                assert response.status_code == 503
                assert "synthetic audit failure" not in response.text
                assert counts() == before
            finally:
                with cluster.admin() as c:
                    c.execute("DROP TRIGGER test_028_audit_failure ON app.audit_events")
                    c.execute("DROP FUNCTION app.test_028_audit_failure()")

            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.upload_requests SET created_at=now()-interval '2 days',expires_at=now()-interval '1 day' WHERE id=%s",
                    (rid,),
                )
            assert client.get(path + "/" + str(rid)).json()["status"] == "expired"
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.upload_requests SET revoked_at=now() WHERE id=%s",
                    (rid,),
                )
            assert client.get(path + "/" + str(rid)).json()["status"] == "revoked"
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.upload_requests SET submitted_at=now() WHERE id=%s",
                    (rid,),
                )
            assert client.get(path + "/" + str(rid)).json()["status"] == "submitted"
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.memberships SET revoked_at=now() WHERE organization_id=%s AND user_id=%s",
                    (org, users["owner"]),
                )
            assert client.get(path).status_code == 403
            assert client.post(path, json=payload, headers=headers).status_code == 403

    print(
        "PASS 028: real owner HTTP/DB authority, digest/expiry, isolation, pagination, audit atomicity and lifecycle states"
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
