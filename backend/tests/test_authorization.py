from unittest.mock import Mock
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from src.access_policy import inventory
from src.apis import create_app
from src.authorization import AccessDenied, OwnerRouter, Permission, membership
from src.config import Settings

ORG = UUID("00000000-0000-0000-0000-000000000001")
USER = UUID("00000000-0000-0000-0000-000000000002")
SECRET = "a" * 43
PROOF = "b" * 43
ORIGIN = "http://127.0.0.1:5173"


@pytest.mark.parametrize("role", ["owner", "reviewer", "viewer", "unknown"])
@pytest.mark.parametrize("permission", [Permission.READ, Permission.WRITE, "admin"])
def test_selected_membership(role, permission):
    ctx = dict(
        user=dict(id=str(USER)),
        memberships=[
            dict(organization_id=str(ORG), role=role),
            dict(organization_id=str(uuid4()), role="owner"),
        ],
    )
    if role in (
        {"owner", "reviewer", "viewer"}
        if permission == "read"
        else {"owner", "reviewer"}
        if permission == "write"
        else set()
    ):
        assert membership(ctx, ORG, permission).role == role
    else:
        with pytest.raises(AccessDenied) as exc:
            membership(ctx, ORG, permission)
        assert exc.value.status == 403


def test_missing_identity_and_membership():
    with pytest.raises(AccessDenied) as exc:
        membership(None, ORG, Permission.READ)
    assert exc.value.status == 401
    with pytest.raises(AccessDenied):
        membership(dict(user=dict(id=str(USER)), memberships=[]), ORG, Permission.READ)


def setup():
    app = create_app(
        Settings(
            _env_file=None,
            environment="test",
            account_local_http=True,
            account_trusted_origins=[ORIGIN],
            account_public_origin=ORIGIN,
        )
    )
    operation = Mock(return_value={"ok": True})
    operation.__name__ = "test_operation"
    router = OwnerRouter()
    router.operation(
        "/orgs/{organization_id}/records", permission="write", methods=["POST"]
    )(operation)
    app.include_router(router)
    store = Mock()
    store.run.side_effect = lambda s, o, p, proof, callback: callback(None, None)
    app.state.business.get_store = Mock(return_value=store)
    return app, store, operation


def test_inventory_and_unclassified_denial():
    app, store, operation = setup()
    assert all(policy for _, policy in inventory(app))

    @app.get("/unclassified")
    def unclassified():
        raise AssertionError("must never run")

    assert inventory(app)[-1] == ("/unclassified", None)
    with TestClient(app) as client:
        assert client.get("/unclassified").status_code == 403
        assert client.post(f"/orgs/{ORG}/records").status_code == 401
    operation.assert_not_called()
    store.run.assert_not_called()


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Origin": ORIGIN},
        {"Origin": "https://evil.test", "X-CSRF-Token": PROOF},
        {"Origin": ORIGIN, "X-CSRF-Token": "invalid"},
        {
            "Origin": ORIGIN,
            "X-CSRF-Token": PROOF,
            "Cookie": f"xs_owner_local={SECRET}; xs_owner_local={SECRET}",
        },
    ],
)
def test_browser_failures_do_not_mutate(headers):
    app, store, operation = setup()
    headers = {"Cookie": f"xs_owner_local={SECRET}", **headers}
    with TestClient(app) as client:
        response = client.post(f"/orgs/{ORG}/records", headers=headers)
        assert response.status_code in {401, 403}
        assert response.headers["cache-control"] == "no-store"
        assert "correlation_id" in response.json()["error"]
        assert SECRET not in response.text
    operation.assert_not_called()
    store.run.assert_not_called()


def test_guard_success_and_storage_failure():
    app, store, operation = setup()
    headers = {
        "Cookie": f"xs_owner_local={SECRET}",
        "Origin": ORIGIN,
        "X-CSRF-Token": PROOF,
    }
    with TestClient(app) as client:
        assert client.post(f"/orgs/{ORG}/records", headers=headers).status_code == 200
        operation.assert_called_once()
        app.state.business.get_store.side_effect = ValueError(
            "private database configuration"
        )
        response = client.post(f"/orgs/{ORG}/records", headers=headers)
        assert response.status_code == 503
        assert "private" not in response.text


def test_unsafe_route_cannot_declare_read():
    with pytest.raises(ValueError):
        OwnerRouter().operation("/wrong", permission="read", methods=["POST"])


def test_owner_router_direct_registration_cannot_bypass_guard():
    app, store, operation = setup()
    router = OwnerRouter()

    @router.get("/bypass")
    def bypass():
        raise AssertionError("unprotected handler ran")

    app.include_router(router)
    assert ("/bypass", None) in inventory(app)
    with TestClient(app) as client:
        assert client.get("/bypass").status_code == 403
    operation.assert_not_called()
