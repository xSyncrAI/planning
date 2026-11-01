from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.exc import OperationalError

from src.apis import create_app
from src.apis.accounts import Registration
from src.config import Settings

ORIGIN = "http://127.0.0.1:5173"
PAYLOAD = {
    "name": "Synthetic Owner",
    "organization_name": "Synthetic Org",
    "email": "Owner+tag@example.test",
    "password": "  glacier synthetic moon 81  ",
}


def client():
    settings = Settings(
        _env_file=None,
        environment="test",
        account_local_http=True,
        account_public_origin=ORIGIN,
        account_trusted_origins=[ORIGIN],
    )
    app = create_app(settings)
    store = Mock()
    store.valid.return_value = True
    app.state.accounts.get_store = Mock(return_value=store)
    return TestClient(app), store


def test_csrf_and_neutral_acceptance(caplog):
    c, store = client()
    response = c.get("/api/v1/auth/csrf", headers={"Origin": ORIGIN})
    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    cookie = response.headers["set-cookie"]
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie and "Domain" not in cookie
    proof = response.json()["csrf_token"]
    headers = {"Origin": ORIGIN, "X-CSRF-Token": proof}
    for _ in range(2):
        r = c.post("/api/v1/auth/register", json=PAYLOAD, headers=headers)
        assert r.status_code == 202 and r.json() == {"status": "registration_received"}
        assert "set-cookie" not in r.headers
    data, encoded = store.register.call_args.args
    assert data.email == PAYLOAD["email"] and encoded.startswith("$argon2id$")
    assert PAYLOAD["password"] not in caplog.text and proof not in caplog.text


def test_rejections_and_safe_errors():
    c, store = client()
    c.get("/api/v1/auth/csrf", headers={"Origin": ORIGIN})
    headers = {"Origin": ORIGIN, "X-CSRF-Token": "a" * 43}
    for h in (
        {},
        {"Origin": "https://evil.test", "X-CSRF-Token": "a" * 43},
        [("Origin", ORIGIN), ("Origin", ORIGIN), ("X-CSRF-Token", "a" * 43)],
        {"Origin": ORIGIN, "X-CSRF-Token": "wrong"},
    ):
        assert (
            c.post("/api/v1/auth/register", json=PAYLOAD, headers=h).status_code == 403
        )
    store.register.assert_not_called()
    store.valid.return_value = False
    assert (
        c.post("/api/v1/auth/register", json=PAYLOAD, headers=headers).status_code
        == 403
    )
    store.valid.return_value = True
    for bad in (
        {**PAYLOAD, "email": "invalid-secret-email"},
        {**PAYLOAD, "password": "short-secret"},
        {**PAYLOAD, "extra": "secret"},
        {**PAYLOAD, "name": "   "},
    ):
        r = c.post("/api/v1/auth/register", json=bad, headers=headers)
        assert r.status_code == 422 and "input" not in r.text and "secret" not in r.text
    for raw in (b"{", b" " * 65537):
        assert (
            c.post("/api/v1/auth/register", content=raw, headers=headers).status_code
            == 422
        )
    store.valid.side_effect = OperationalError(
        "sensitive-sql", {}, Exception("sensitive")
    )
    r = c.post("/api/v1/auth/register", json=PAYLOAD, headers=headers)
    assert r.status_code == 503 and "sensitive" not in r.text
    store.valid.side_effect = RuntimeError("sensitive")
    assert (
        c.post("/api/v1/auth/register", json=PAYLOAD, headers=headers).status_code
        == 500
    )


def test_bootstrap_origin_and_secure_cookie():
    c, store = client()
    assert c.get("/api/v1/auth/csrf").status_code == 403
    assert (
        c.get("/api/v1/auth/csrf", headers={"Referer": ORIGIN + "/signup"}).status_code
        == 200
    )
    headers = [("Origin", ORIGIN), ("Origin", ORIGIN)]
    assert c.get("/api/v1/auth/csrf", headers=headers).status_code == 403
    app = create_app(Settings(_env_file=None))
    app.state.accounts.get_store = Mock(return_value=store)
    secure = TestClient(app, base_url="https://localhost").get(
        "/api/v1/auth/csrf", headers={"Origin": "https://localhost"}
    )
    assert "__Host-xs_prelogin=" in secure.headers["set-cookie"]
    assert "Secure" in secure.headers["set-cookie"]


def test_optional_database_and_normalization():
    c = TestClient(create_app(Settings(_env_file=None)))
    assert c.get("/health/live").status_code == 200
    for path, method in (("/csrf", c.get), ("/register", c.post)):
        r = method("/api/v1/auth" + path)
        assert r.status_code == 503
        assert r.json()["error"]["code"] == "dependency_unavailable"
    data = Registration(**{**PAYLOAD, "email": " Owner+Tag@Example.test "})
    assert data.email == "Owner+Tag@Example.test"


@pytest.mark.parametrize(
    "changes",
    [
        {"environment": "production", "account_local_http": True},
        {"account_trusted_origins": ["http://evil.test"]},
        {"account_trusted_origins": ["https://*.test"]},
        {"account_trusted_origins": ["https://localhost/path"]},
        {"account_public_origin": "http://localhost"},
        {"account_public_origin": "https://@localhost"},
        {"account_public_origin": "https://localhost?"},
        {"account_public_origin": "https://localhost#"},
    ],
)
def test_unsafe_config(changes):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **changes)


def test_https_required_without_local_exception():
    app = create_app(Settings(_env_file=None))
    app.state.accounts.get_store = Mock(return_value=Mock())
    r = TestClient(app).get(
        "/api/v1/auth/csrf", headers={"Origin": "https://localhost"}
    )
    assert r.status_code == 403
