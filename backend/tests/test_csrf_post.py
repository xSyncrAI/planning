from unittest.mock import Mock

from sqlalchemy.exc import OperationalError

from tests.test_accounts import ORIGIN, client


def test_post_bootstrap_no_referrer_and_owner_rotation():
    c, store = client()
    r = c.post("/api/v1/auth/csrf", headers={"Origin": ORIGIN})
    assert r.status_code == 200 and len(r.json()["csrf_token"]) == 43
    assert r.headers["cache-control"] == "no-store"
    assert "HttpOnly" in r.headers["set-cookie"]
    store.bootstrap.assert_called_once()
    c.cookies.set("xs_owner_local", "a" * 43)
    store.rotate_owner_proof.return_value = True
    r = c.post("/api/v1/auth/csrf", headers={"Origin": ORIGIN})
    assert r.status_code == 200 and "set-cookie" not in r.headers
    store.rotate_owner_proof.assert_called_once()
    assert store.bootstrap.call_count == 1
    assert "expires_at" not in r.json()


def test_post_rejects_untrusted_before_persistence_and_nonempty_body():
    c, store = client()
    runtime = c.app.state.accounts
    original = runtime.get_store
    runtime.get_store = Mock(side_effect=AssertionError("must not access storage"))
    for headers in (
        {},
        {"Referer": ORIGIN + "/verify-email"},
        {"Origin": "null"},
        {"Origin": "https://evil.test", "Referer": ORIGIN},
        [("Origin", ORIGIN), ("Origin", ORIGIN)],
    ):
        r = c.post("/api/v1/auth/csrf", headers=headers)
        assert r.status_code == 403 and "set-cookie" not in r.headers
    r = c.post("/api/v1/auth/csrf", headers={"Origin": ORIGIN}, content=b"{}")
    assert r.status_code == 422
    runtime.get_store.assert_not_called()
    store.bootstrap.assert_not_called()
    runtime.get_store = original
    assert c.get("/api/v1/auth/csrf", headers={"Referer": ORIGIN}).status_code == 200


def test_post_outage_is_safe():
    c, _ = client()
    c.app.state.accounts.get_store.side_effect = OperationalError(
        "private sql", {}, Exception("secret")
    )
    r = c.post("/api/v1/auth/csrf", headers={"Origin": ORIGIN})
    assert r.status_code == 503 and "secret" not in r.text
    assert r.headers["cache-control"] == "no-store"


def test_post_contract_has_origin_and_no_secret_request_body():
    c, _ = client()
    operation = c.app.openapi()["paths"]["/api/v1/auth/csrf"]["post"]
    assert "requestBody" not in operation
    assert any(p["name"] == "Origin" and p["required"] for p in operation["parameters"])
    assert not any(p["name"] == "X-CSRF-Token" for p in operation["parameters"])
    assert (
        operation["responses"]["200"]["headers"]["Cache-Control"]["schema"]["const"]
        == "no-store"
    )
