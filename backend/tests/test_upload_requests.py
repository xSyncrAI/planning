"""028 HTTP boundaries and secret projections; no email/provider activity."""

from datetime import datetime, timezone
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.datastructures import QueryParams

from src import upload_requests as service
from src.apis import create_app
from src.apis import upload_requests as routes
from src.authorization import AccessDenied, Principal
from src.config import Settings

ORG, USER, BATCH = uuid4(), uuid4(), uuid4()
ORIGIN = "http://127.0.0.1:5173"
PATH = f"/api/v1/organizations/{ORG}/upload-requests"
PAYLOAD = dict(
    batch_id=str(BATCH),
    client_name="Synthetic client",
    destination_email="recipient@EXAMPLE.test",
)
HEADERS = {"Origin": ORIGIN, "X-CSRF-Token": "b" * 43}


def row():
    return dict(
        id=uuid4(),
        organization_id=ORG,
        batch_id=BATCH,
        client_id=uuid4(),
        created_by=USER,
        client_name="Synthetic client",
        destination_email="recipient@example.test",
        created_at=datetime.now(timezone.utc),
        expires_at=datetime.now(timezone.utc),
        status="active",
        secret_digest="DIGEST_CANARY",
        invitation_token="TOKEN_CANARY",
    )


class Result:
    def __init__(self, rows):
        self.rows = rows

    def mappings(self):
        return self

    def first(self):
        return self.rows[0] if self.rows else None

    def __iter__(self):
        return iter(self.rows)


def app_for(role="owner", connection=None):
    app = create_app(
        Settings(
            _env_file=None,
            environment="test",
            account_local_http=True,
            account_trusted_origins=[ORIGIN],
            account_public_origin=ORIGIN,
        )
    )

    class Store:
        calls = 0

        def run(self, secret, org, permission, proof, callback, **kw):
            self.calls += 1
            assert org == ORG
            return callback(connection, Principal(USER, org, role))

    store = Store()
    app.state.business.get_store = lambda: store
    return app, store


@pytest.mark.parametrize(
    "change",
    [
        dict(client_name=" "),
        dict(client_name="a" * 201),
        dict(client_name="a\nb"),
        dict(destination_email="invalid"),
        dict(destination_email="a@example.test\r\nInjected: yes"),
        dict(batch_id="not-a-uuid"),
        dict(expires_at="2099-01-01"),
        dict(invitation_token="caller-controlled"),
        dict(client_id=str(uuid4())),
    ],
)
def test_command_rejects_ambiguous_or_caller_controlled_fields(change):
    with pytest.raises(ValueError):
        service.Command.model_validate({**PAYLOAD, **change})


def test_command_normalizes_without_claiming_mailbox_verification():
    cmd = service.Command.model_validate({**PAYLOAD, "client_name": " Name "})
    assert cmd.client_name == "Name"
    assert cmd.destination_email == "recipient@example.test"


@pytest.mark.parametrize("role", ["reviewer", "viewer", "other"])
@pytest.mark.parametrize(
    "method,suffix", [("get", ""), ("get", "/" + str(uuid4())), ("post", "")]
)
def test_nonowners_are_denied_before_service_access(role, method, suffix):
    app, _ = app_for(role)
    with TestClient(app) as client:
        client.cookies.set("xs_owner_local", "a" * 43)
        response = getattr(client, method)(PATH + suffix, headers=HEADERS)
    assert response.status_code == 403
    assert response.headers["cache-control"] == "no-store"


def test_signed_out_and_invalid_browser_context_never_reach_storage():
    app, store = app_for()
    with TestClient(app) as client:
        assert client.get(PATH).status_code == 401
        client.cookies.set("xs_owner_local", "a" * 43)
        assert client.post(PATH, json=PAYLOAD).status_code == 403
        assert (
            client.post(
                PATH, json=PAYLOAD, headers={**HEADERS, "Origin": "https://evil.test"}
            ).status_code
            == 403
        )
    assert store.calls == 0


def test_creation_reauthorizes_and_returns_token_once(monkeypatch):
    app, store = app_for()
    calls = []

    def create(c, p, cmd, correlation):
        calls.append((cmd, correlation))
        return {**row(), "invitation_token": "s" * 43}

    monkeypatch.setattr(routes.service, "create", create)
    with TestClient(app) as client:
        client.cookies.set("xs_owner_local", "a" * 43)
        result = client.post(PATH, json=PAYLOAD, headers=HEADERS)
    assert result.status_code == 201
    assert result.json()["invitation_token"] == "s" * 43
    assert store.calls == 2 and len(calls) == 1
    assert result.headers["cache-control"] == "no-store"


def test_read_projection_omits_secrets_and_scopes_creator():
    seen = []

    class Connection:
        def execute(self, sql, params):
            seen.append((str(sql), params))
            return Result([row()])

    app, _ = app_for(connection=Connection())
    with TestClient(app) as client:
        client.cookies.set("xs_owner_local", "a" * 43)
        for suffix in ("", "/" + str(uuid4())):
            response = client.get(PATH + suffix)
            assert response.status_code == 200
            assert "CANARY" not in response.text
            assert "secret_digest" not in response.text
            assert "invitation_token" not in response.text
    assert all(
        "r.created_by=:uid" in sql and params["uid"] == USER and params["org"] == ORG
        for sql, params in seen
    )


@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=101",
        "limit=true",
        "limit=1&limit=2",
        "unknown=x",
        "cursor=",
        "cursor=invalid",
        "batch_id=bad",
    ],
)
def test_bad_queries_fail_closed(query):
    with pytest.raises(AccessDenied) as error:
        service.boundary(
            SimpleNamespace(query_params=QueryParams(query)),
            Principal(USER, ORG, "owner"),
        )
    assert error.value.status == 422


def test_cursor_cannot_cross_owner_organization_or_filter():
    principal = Principal(USER, ORG, "owner")
    token = service.encode(
        [
            1,
            ["upload-requests-v1", str(ORG), str(USER), None],
            None,
            [datetime.now(timezone.utc).isoformat(), str(uuid4())],
        ]
    )
    request = SimpleNamespace(query_params=QueryParams({"cursor": token}))
    assert service.boundary(request, principal)[3]
    for other in (Principal(uuid4(), ORG, "owner"), Principal(USER, uuid4(), "owner")):
        with pytest.raises(AccessDenied):
            service.boundary(request, other)
    request.query_params = QueryParams({"cursor": token, "batch_id": str(BATCH)})
    with pytest.raises(AccessDenied):
        service.boundary(request, principal)


@pytest.mark.parametrize("position", [0, 1], ids=["timestamp", "uuid"])
@pytest.mark.parametrize("value", [1, {}, [], None, True, 1.5])
def test_nonstring_cursor_keys_return_safe_http_error(position, value):
    class Connection:
        def execute(self, *args):
            raise AssertionError("Malformed cursor must not reach the query")

    app, _ = app_for(connection=Connection())
    last = ["2026-11-20T00:00:00+00:00", str(uuid4())]
    last[position] = value
    token = service.encode(
        [1, ["upload-requests-v1", str(ORG), str(USER), None], None, last]
    )
    correlation = str(uuid4())
    with TestClient(app, raise_server_exceptions=False) as client:
        client.cookies.set("xs_owner_local", "a" * 43)
        result = client.get(
            PATH,
            params={"cursor": token},
            headers={"X-Correlation-ID": correlation},
        )
    assert result.status_code == 422
    assert result.json() == {
        "error": {
            "code": "invalid_intake",
            "correlation_id": correlation,
            "details": [],
        }
    }
    assert result.headers["x-correlation-id"] == correlation
    assert result.headers["cache-control"] == "no-store"


def test_missing_and_foreign_invitation_share_not_found():
    class Connection:
        def execute(self, *args):
            return Result([])

    with pytest.raises(AccessDenied) as error:
        service.inspect(Connection(), Principal(USER, ORG, "owner"), uuid4())
    assert (error.value.status, error.value.code) == (404, "not_found")


def test_only_token_digest_is_sent_to_database(monkeypatch):
    seen = []
    monkeypatch.setattr(service.secrets, "token_urlsafe", lambda n: "s" * 43)

    class Connection:
        def scalar(self, sql, params):
            seen.append(params)
            return {"id": params["rid"]}

        def execute(self, sql, params):
            return Result([{**row(), "id": params["rid"]}])

    value = service.create(
        Connection(),
        Principal(USER, ORG, "owner"),
        service.Command.model_validate(PAYLOAD),
        uuid4(),
    )
    assert value["invitation_token"] == "s" * 43
    assert seen[0]["digest"] == service.digest("s" * 43)
    assert len(seen[0]["digest"]) == 32 and "s" * 43 not in repr(seen)


def test_media_size_and_validation_errors_do_not_echo_input():
    app, _ = app_for()
    with TestClient(app) as client:
        client.cookies.set("xs_owner_local", "a" * 43)
        assert client.post(PATH, content="x", headers=HEADERS).status_code == 415
        response = client.post(
            PATH, json={**PAYLOAD, "secret": "TOKEN_CANARY"}, headers=HEADERS
        )
        assert response.status_code == 422 and "CANARY" not in response.text
        response = client.post(
            PATH,
            content="x" * 32769,
            headers={**HEADERS, "Content-Type": "application/json"},
        )
        assert response.status_code == 413
