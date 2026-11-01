"""Verification behavior at browser, mail, and proxy boundaries."""

from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError
from starlette.requests import Request

from src.apis import create_app
from src.config import Settings
from src.verification import VerificationMail, source_ip

ORIGIN = "http://127.0.0.1:5173"
TOKEN = "a" * 43


def client(**overrides):
    settings = Settings(
        _env_file=None,
        environment="test",
        account_local_http=True,
        account_public_origin=ORIGIN,
        account_trusted_origins=[ORIGIN],
        account_smtp_host="mailpit",
        **overrides,
    )
    app = create_app(settings)
    store = Mock()
    store.valid.return_value = True
    store.request_verification.return_value = "Owner@example.test"
    store.confirm_verification.return_value = True
    app.state.accounts.get_store = Mock(return_value=store)
    app.state.accounts.mail = Mock()
    app.state.accounts.mail.configured.return_value = True
    c = TestClient(app, client=("192.0.2.10", 1234))
    c.get("/api/v1/auth/csrf", headers={"Origin": ORIGIN})
    return c, store, {"Origin": ORIGIN, "X-CSRF-Token": "b" * 43}


def test_request_neutrality_and_confirm(caplog):
    c, s, h = client()
    for recipient in ("Owner@example.test", None):
        s.request_verification.return_value = recipient
        r = c.post(
            "/api/v1/auth/verification/request",
            json={"email": "  OWNER@Example.test  "},
            headers=h,
        )
        assert r.status_code == 202 and r.json() == {"status": "verification_requested"}
        assert (
            r.headers["cache-control"] == "no-store" and "set-cookie" not in r.headers
        )
        assert s.request_verification.call_args.args[:2] == (
            "owner@example.test",
            "192.0.2.10",
        )
        secret = s.request_verification.call_args.args[2]
        assert len(secret) == 43 and secret not in r.text + caplog.text
    r = c.post("/api/v1/auth/verification/confirm", json={"token": TOKEN}, headers=h)
    assert r.status_code == 200 and r.json() == {"status": "email_verified"}
    assert "set-cookie" not in r.headers and TOKEN not in caplog.text
    s.confirm_verification.return_value = False
    r = c.post("/api/v1/auth/verification/confirm", json={"token": TOKEN}, headers=h)
    assert (
        r.status_code == 400
        and r.json()["error"]["code"] == "invalid_verification_token"
    )
    for token in ("bad", "", "x" * 44):
        assert (
            c.post(
                "/api/v1/auth/verification/confirm", json={"token": token}, headers=h
            ).status_code
            == 400
        )


@pytest.mark.parametrize(
    "route,body",
    [("request", {"email": "owner@example.test"}), ("confirm", {"token": TOKEN})],
)
def test_csrf_origin_and_failures(route, body):
    c, s, h = client()
    path = "/api/v1/auth/verification/" + route
    for headers in (
        {},
        {**h, "Origin": "https://evil.test"},
        {**h, "X-CSRF-Token": "bad"},
    ):
        assert c.post(path, json=body, headers=headers).status_code == 403
    s.valid.return_value = False
    assert c.post(path, json=body, headers=h).status_code == 403
    s.request_verification.assert_not_called()
    s.confirm_verification.assert_not_called()
    s.valid.return_value = True
    assert c.get(path).status_code == 405
    for raw in (b"{", b" " * 65537):
        assert c.post(path, content=raw, headers=h).status_code == 422
    s.valid.side_effect = OperationalError("sensitive", {}, Exception("secret"))
    r = c.post(path, json=body, headers=h)
    assert r.status_code == 503 and "sensitive" not in r.text


def test_missing_mail_is_neutral_and_diagnostics_without_dependencies():
    c, s, h = client()
    c.app.state.accounts.mail.configured.return_value = False
    assert (
        c.post(
            "/api/v1/auth/verification/request",
            json={"email": "unknown@example.test"},
            headers=h,
        ).status_code
        == 503
    )
    s.request_verification.assert_not_called()
    with TestClient(create_app(Settings(_env_file=None))) as diagnostic:
        assert diagnostic.get("/health/live").status_code == 200
        assert (
            diagnostic.post(
                "/api/v1/auth/verification/confirm", json={"token": TOKEN}
            ).status_code
            == 503
        )


def test_delivery_occurs_after_store_returns_and_failures_neutral():
    c, s, h = client()
    events = []
    s.request_verification.side_effect = lambda *args: (
        events.append("committed") or "owner@example.test"
    )
    c.app.state.accounts.mail.send.side_effect = lambda *args: (
        events.append("smtp") or False
    )
    r = c.post(
        "/api/v1/auth/verification/request",
        json={"email": "owner@example.test"},
        headers=h,
    )
    assert r.status_code == 202 and events == ["committed", "smtp"]


def test_mail_content_and_failure_logs(caplog):
    settings = Settings(_env_file=None, account_smtp_host="mailpit")
    mail = VerificationMail(settings)
    with patch("src.verification.smtplib.SMTP") as smtp:
        assert mail.send("owner@example.test", TOKEN)
        msg = smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
        assert msg["To"] == "owner@example.test"
        assert (
            settings.account_public_origin + "/verify-email#token=" + TOKEN
            in msg.get_content()
        )
        assert (
            "24 hours" in msg.get_content()
            and "does not sign you in" in msg.get_content()
        )
        smtp.assert_called_once_with("mailpit", 1025, timeout=5.0)
    for exc in (TimeoutError("secret " + TOKEN), OSError("secret " + TOKEN)):
        with patch("src.verification.smtplib.SMTP", side_effect=exc):
            assert not mail.send("owner@example.test", TOKEN)
    assert TOKEN not in caplog.text and "owner@example.test" not in caplog.text


def request(peer, headers, networks):
    app = Mock()
    app.state.settings.account_trusted_proxies = networks
    return Request(
        {"type": "http", "client": (peer, 1234), "headers": headers, "app": app}
    )


def test_source_ip_trust_and_spoofing():
    assert (
        source_ip(request("192.0.2.1", [(b"x-forwarded-for", b"198.51.100.1")], []))
        == "192.0.2.1"
    )
    assert (
        source_ip(
            request(
                "192.0.2.1",
                [(b"x-forwarded-for", b"198.51.100.1, 192.0.2.2")],
                ["192.0.2.0/24"],
            )
        )
        == "198.51.100.1"
    )
    assert source_ip(request("192.0.2.1", [], ["192.0.2.0/24"])) == "192.0.2.1"
    for headers in (
        [(b"x-forwarded-for", b"invalid")],
        [(b"x-forwarded-for", b"198.51.100.1"), (b"x-forwarded-for", b"198.51.100.2")],
    ):
        with pytest.raises(ValueError):
            source_ip(request("192.0.2.1", headers, ["192.0.2.0/24"]))
    with pytest.raises(ValueError):
        Settings(_env_file=None, account_trusted_proxies=["0.0.0.0/0"])
