"""Recovery API contracts, browser protection, hashing and private mail."""

from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from src.apis import create_app
from src.config import Settings
from src.passwords import PasswordRejected, PasswordUnavailable
from src.verification import VerificationMail

ORIGIN = "http://127.0.0.1:5173"
TOKEN = "a" * 43
PASSWORD = "  synthetic recovery glacier 81 ☃  "


def client():
    app = create_app(
        Settings(
            _env_file=None,
            environment="test",
            account_local_http=True,
            account_public_origin=ORIGIN,
            account_trusted_origins=[ORIGIN],
            account_smtp_host="mailpit",
        )
    )
    store = Mock()
    store.valid.return_value = True
    store.owner_context.return_value = None
    store.valid_owner_proof.return_value = True
    store.request_recovery.return_value = "Owner@example.test"
    store.begin_recovery.return_value = {
        "attempt_id": "00000000-0000-0000-0000-000000000001"
    }
    store.finish_recovery.return_value = "password_reset"
    app.state.accounts.get_store = Mock(return_value=store)
    app.state.accounts.mail = Mock()
    app.state.accounts.mail.configured.return_value = True
    app.state.accounts.passwords.hash = Mock(return_value="$argon2id$synthetic-test")
    c = TestClient(app, client=("192.0.2.1", 1234))
    r = c.get("/api/v1/auth/csrf", headers={"Origin": ORIGIN})
    return c, store, {"Origin": ORIGIN, "X-CSRF-Token": r.json()["csrf_token"]}, app


def confirm(c, h, **overrides):
    return c.post(
        "/api/v1/auth/recovery/confirm",
        headers=h,
        json={"token": TOKEN, "password": PASSWORD, **overrides},
    )


def test_request_neutrality_and_confirmation(caplog):
    c, s, h, app = client()
    for recipient in ("Owner@example.test", None):
        s.request_recovery.return_value = recipient
        r = c.post(
            "/api/v1/auth/recovery/request",
            headers=h,
            json={"email": "  OWNER@Example.test "},
        )
        assert r.status_code == 202 and r.json() == {"status": "recovery_requested"}
        assert (
            r.headers["cache-control"] == "no-store" and "set-cookie" not in r.headers
        )
        assert s.request_recovery.call_args.args[:2] == (
            "owner@example.test",
            "192.0.2.1",
        )
        secret = s.request_recovery.call_args.args[2]
        assert len(secret) == 43 and secret not in r.text + caplog.text
    r = confirm(c, h)
    assert r.status_code == 200 and r.json() == {"status": "password_reset"}
    app.state.accounts.passwords.hash.assert_called_once_with(PASSWORD)
    assert TOKEN not in r.text + caplog.text and PASSWORD not in r.text + caplog.text
    assert "set-cookie" not in r.headers


def test_owner_proof_and_no_fallback():
    c, s, h, app = client()
    c.cookies.set("xs_owner_local", "o" * 43, domain="testserver.local", path="/")
    s.owner_context.return_value = {"user": {"id": "owner"}}
    s.valid_owner_proof.return_value = False
    assert confirm(c, h).status_code == 403
    s.begin_recovery.assert_not_called()
    s.valid_owner_proof.return_value = True
    r = confirm(c, h)
    assert r.status_code == 200 and "Max-Age=0" in r.headers["set-cookie"]
    assert s.finish_recovery.call_args.args[2:] == (True, "o" * 43, h["X-CSRF-Token"])
    assert c.get("/api/v1/auth/me").status_code == 401


@pytest.mark.parametrize("path", ["request", "confirm"])
def test_browser_input_and_safe_failures(path):
    c, s, h, app = client()
    payload = (
        {"email": "owner@example.test"}
        if path == "request"
        else {"token": TOKEN, "password": PASSWORD}
    )
    url = "/api/v1/auth/recovery/" + path
    for headers in (
        {},
        {**h, "Origin": "https://evil.test"},
        {**h, "X-CSRF-Token": "bad"},
        [("Origin", ORIGIN), ("Origin", ORIGIN), ("X-CSRF-Token", h["X-CSRF-Token"])],
        {**h, "Cookie": "xs_owner_local=" + "o" * 43 + "; xs_owner_local=" + "p" * 43},
    ):
        r = c.post(url, headers=headers, json=payload)
        assert r.status_code == 403
    s.request_recovery.assert_not_called()
    s.begin_recovery.assert_not_called()
    for bad in (
        {**payload, "extra": "secret"},
        {"email": "bad"} if path == "request" else {**payload, "password": "short"},
    ):
        r = c.post(url, headers=h, json=bad)
        assert r.status_code == 422 and "secret" not in r.text
    assert c.post(url, headers=h, content="x" * 65537).status_code == 422
    s.valid.return_value = False
    assert c.post(url, headers=h, json=payload).status_code == 403
    s.valid.return_value = True
    app.state.accounts.get_store.side_effect = OperationalError(
        "private", {}, Exception("secret")
    )
    r = c.post(url, headers=h, json=payload)
    assert r.status_code == 503 and "private" not in r.text
    assert "set-cookie" not in r.headers


def test_invalid_policy_capacity_and_throttle():
    c, s, h, app = client()
    assert confirm(c, h, token="bad").status_code == 400
    s.begin_recovery.assert_not_called()
    app.state.accounts.passwords.hash.assert_not_called()
    for status, code in [("invalid_reset_token", 400), ("forbidden", 403)]:
        s.finish_recovery.return_value = status
        r = confirm(c, h)
        assert r.status_code == code and "set-cookie" not in r.headers
    app.state.accounts.passwords.hash.side_effect = PasswordRejected
    assert confirm(c, h).status_code == 422
    app.state.accounts.passwords.hash.side_effect = PasswordUnavailable
    assert confirm(c, h).status_code == 503
    app.state.accounts.passwords.hash.reset_mock()
    s.begin_recovery.return_value = {"retry_after": 900}
    r = confirm(c, h)
    assert r.status_code == 429 and r.headers["retry-after"] == "900"
    app.state.accounts.passwords.hash.assert_not_called()
    s.begin_recovery.return_value = {
        "attempt_id": "00000000-0000-0000-0000-000000000001"
    }
    app.state.accounts.passwords.hash.side_effect = None
    s.finish_recovery.side_effect = OperationalError("private", {}, Exception("secret"))
    r = confirm(c, h)
    assert r.status_code == 503 and "set-cookie" not in r.headers


def test_missing_mail_and_invalid_forwarding():
    c, s, h, app = client()
    app.state.accounts.mail.configured.return_value = False
    assert (
        c.post(
            "/api/v1/auth/recovery/request",
            headers=h,
            json={"email": "owner@example.test"},
        ).status_code
        == 503
    )
    s.request_recovery.assert_not_called()
    app.state.accounts.mail.configured.return_value = True
    app.state.settings.account_trusted_proxies = ["192.0.2.0/24"]
    assert confirm(c, {**h, "X-Forwarded-For": "bad"}).status_code == 403
    s.begin_recovery.assert_not_called()


def test_recovery_mail_fragment_and_safe_failure(caplog):
    settings = Settings(
        _env_file=None,
        environment="test",
        account_local_http=True,
        account_public_origin=ORIGIN,
        account_trusted_origins=[ORIGIN],
        account_smtp_host="mailpit",
    )
    mail = VerificationMail(settings)
    with patch("src.verification.smtplib.SMTP") as smtp:
        assert mail.send_recovery("owner@example.test", TOKEN)
        message = smtp.return_value.__enter__.return_value.send_message.call_args.args[
            0
        ]
        assert message["Subject"] == "Reset your xSyncrAI password"
        content = message.get_content()
        assert ORIGIN + "/reset-password#token=" + TOKEN in content
        assert "30 minutes" in content and "?token=" not in content
    with patch(
        "src.verification.smtplib.SMTP", side_effect=OSError("private " + TOKEN)
    ):
        assert not mail.send_recovery("owner@example.test", TOKEN)
    assert TOKEN not in caplog.text and "private" not in caplog.text
