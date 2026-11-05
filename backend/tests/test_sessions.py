import re
from datetime import datetime, timedelta, timezone
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from src.apis import create_app
from src.config import Settings
from src.passwords import PasswordService, PasswordUnavailable

ORIGIN = "http://127.0.0.1:5173"
PASSWORD = "  synthetic glacier 81 ☃  "
CONTEXT = {
    "user": {
        "id": "00000000-0000-0000-0000-000000000001",
        "display_name": "Owner",
        "email": "owner@example.test",
    },
    "expires_at": (datetime.now(timezone.utc) + timedelta(hours=8)).isoformat(),
    "memberships": [],
}


def setup(monkeypatch):
    app = create_app(
        Settings(
            _env_file=None,
            environment="test",
            account_local_http=True,
            account_public_origin=ORIGIN,
            account_trusted_origins=[ORIGIN],
        )
    )
    store = Mock()
    store.valid.return_value = True
    store.begin_login.return_value = {
        "attempt_id": "00000000-0000-0000-0000-000000000001",
        "password_hash": "private-hash",
    }
    store.finish_login.return_value = {
        "status": "authenticated",
        "expires_at": CONTEXT["expires_at"],
    }
    store.owner_context.return_value = CONTEXT
    store.rotate_owner_proof.return_value = True
    store.valid_owner_proof.return_value = True
    store.logout_owner.return_value = "logged_out"
    app.state.accounts.get_store = Mock(return_value=store)
    app.state.accounts.passwords.verify = Mock(return_value=True)
    monkeypatch.setattr("src.apis.accounts.source_ip", lambda r: "192.0.2.1")
    client = TestClient(app)
    proof = client.get("/api/v1/auth/csrf", headers={"Origin": ORIGIN}).json()[
        "csrf_token"
    ]
    headers = {"Origin": ORIGIN, "X-CSRF-Token": proof}
    return client, store, headers, app


def submit(c, headers, **changes):
    return c.post(
        "/api/v1/auth/login",
        headers=headers,
        json={"email": " Owner@Example.test ", "password": PASSWORD, **changes},
    )


def test_session_success_rotation_and_logout(monkeypatch, caplog):
    c, store, h, app = setup(monkeypatch)
    response = submit(c, h)
    assert response.status_code == 200
    assert response.json()["status"] == "authenticated"
    cookie = response.headers["set-cookie"]
    assert (
        "xs_owner_local=" in cookie
        and "HttpOnly" in cookie
        and "SameSite=lax" in cookie
        and "Domain" not in cookie
    )
    assert 28000 < max(map(int, re.findall(r"Max-Age=(\d+)", cookie))) <= 28800
    assert "Max-Age=0" in cookie
    store.begin_login.assert_called_once_with("owner@example.test", "192.0.2.1")
    app.state.accounts.passwords.verify.assert_called_once_with(
        PASSWORD, "private-hash"
    )
    assert c.get("/api/v1/auth/me").json() == CONTEXT
    fresh = c.get("/api/v1/auth/csrf", headers={"Origin": ORIGIN})
    assert fresh.status_code == 200
    store.rotate_owner_proof.assert_called_once()
    r = c.post(
        "/api/v1/auth/logout",
        headers={"Origin": ORIGIN, "X-CSRF-Token": fresh.json()["csrf_token"]},
    )
    assert r.status_code == 200 and r.json() == {"status": "logged_out"}
    assert "Max-Age=0" in r.headers["set-cookie"]
    assert c.get("/api/v1/auth/me").status_code == 401
    assert PASSWORD not in caplog.text and "private-hash" not in caplog.text
    assert response.json()["csrf_token"] not in caplog.text


def test_login_protection_input_and_dependency_failures(monkeypatch):
    c, store, h, app = setup(monkeypatch)
    for headers in (
        {},
        {**h, "Origin": "https://evil.test"},
        {**h, "X-CSRF-Token": "bad"},
        [("Origin", ORIGIN), ("Origin", ORIGIN), ("X-CSRF-Token", h["X-CSRF-Token"])],
    ):
        assert submit(c, headers).status_code == 403
    store.begin_login.assert_not_called()
    for changes in (
        {"password": "short"},
        {"email": "bad"},
        {"extra": "secret"},
        {"password": "x" * 129},
    ):
        r = submit(c, h, **changes)
        assert r.status_code == 422 and PASSWORD not in r.text
    assert (
        c.post("/api/v1/auth/login", headers=h, content="x" * 65537).status_code == 422
    )
    store.begin_login.assert_not_called()
    for status, code in [
        ("unauthenticated", 401),
        ("email_verification_required", 403),
        ("forbidden", 403),
    ]:
        store.finish_login.return_value = {"status": status}
        r = submit(c, h)
        assert (
            r.status_code == code
            and r.json()["error"]["code"] == status
            and "set-cookie" not in r.headers
        )
    store.begin_login.return_value = {"retry_after": 900}
    app.state.accounts.passwords.verify.reset_mock()
    r = submit(c, h)
    assert r.status_code == 429 and r.headers["retry-after"] == "900"
    app.state.accounts.passwords.verify.assert_not_called()
    store.begin_login.side_effect = OperationalError("private", {}, Exception("secret"))
    r = submit(c, h)
    assert r.status_code == 503 and "private" not in r.text and "secret" not in r.text


def test_finalize_failure_and_logout_proof(monkeypatch):
    c, store, h, app = setup(monkeypatch)
    store.finish_login.side_effect = OperationalError(
        "private", {}, Exception("secret")
    )
    r = submit(c, h)
    assert r.status_code == 503 and "set-cookie" not in r.headers
    store.finish_login.side_effect = None
    submit(c, h)
    for headers in (
        {},
        {**h, "Origin": "https://evil.test"},
        {**h, "X-CSRF-Token": "bad"},
    ):
        assert c.post("/api/v1/auth/logout", headers=headers).status_code == 403
    store.valid_owner_proof.return_value = False
    assert c.post("/api/v1/auth/logout", headers=h).status_code == 403
    store.owner_context.return_value = None
    assert c.post("/api/v1/auth/logout", headers=h).status_code == 401
    store.valid_owner_proof.return_value = True
    store.logout_owner.side_effect = OperationalError(
        "private", {}, Exception("secret")
    )
    r = c.post("/api/v1/auth/logout", headers=h)
    assert r.status_code == 503 and "set-cookie" not in r.headers


def test_invalid_duplicate_and_foreign_cookies(monkeypatch):
    c, store, h, app = setup(monkeypatch)
    for cookie in [
        "xs_prelogin_local=" + "a" * 43,
        "xs_upload_local=" + "a" * 43,
        "xs_owner_local=bad",
        "xs_owner_local=" + "a" * 43 + "; xs_owner_local=" + "b" * 43,
    ]:
        assert c.get("/api/v1/auth/me", headers={"Cookie": cookie}).status_code == 401
    store.owner_context.assert_not_called()
    submit(c, h)
    store.owner_context.return_value = None
    assert c.get("/api/v1/auth/me").status_code == 401
    store.owner_context.side_effect = OperationalError(
        "private", {}, Exception("secret")
    )
    assert c.get("/api/v1/auth/me").status_code == 503


def test_password_verify_dummy_exact_and_capacity():
    service = PasswordService()
    encoded = service.hash(PASSWORD)
    assert service.verify(PASSWORD, encoded)
    assert not service.verify(PASSWORD.strip(), encoded)
    assert not service.verify(PASSWORD, None)
    with pytest.raises(PasswordUnavailable):
        service.verify(PASSWORD, "invalid-hash")
    service.slots.acquire()
    service.slots.acquire()
    with pytest.raises(PasswordUnavailable):
        service.verify(PASSWORD, encoded)


def test_secure_owner_cookie_and_transport(monkeypatch):
    c, store, h, app = setup(monkeypatch)
    settings = app.state.settings
    settings.account_local_http = False
    settings.account_trusted_origins = ["https://owner.example.test"]
    with TestClient(app, base_url="https://owner.example.test") as secure:
        proof = secure.get(
            "/api/v1/auth/csrf", headers={"Origin": "https://owner.example.test"}
        ).json()["csrf_token"]
        h = {"Origin": "https://owner.example.test", "X-CSRF-Token": proof}
        r = submit(secure, h)
        assert r.status_code == 200
        cookie = r.headers["set-cookie"]
        assert (
            "__Host-xs_owner=" in cookie and "Secure" in cookie and "HttpOnly" in cookie
        )
        assert "Domain" not in cookie and "Path=/" in cookie
        assert secure.get("/api/v1/auth/me").status_code == 200
    c.cookies.set("__Host-xs_owner", "a" * 43)
    assert c.get("/api/v1/auth/me").status_code == 401
