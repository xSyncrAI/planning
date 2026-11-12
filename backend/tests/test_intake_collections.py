from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.apis import create_app
from src.authorization import AccessDenied
from src.config import Settings
from src.intake_collections import boundary


@pytest.mark.parametrize(
    "query",
    [
        {"limit": "0"},
        {"limit": "101"},
        {"limit": "x"},
        {"cursor": "x"},
        {"cursor": "a" * 1025},
        {"extra": "x"},
    ],
)
def test_invalid_cursor_bounds(query):
    with pytest.raises(AccessDenied) as error:
        boundary(query, "batches", uuid4(), None)
    assert error.value.status == 422


@pytest.mark.parametrize("kind", ["batches", "documents"])
def test_collection_denials_and_no_store(kind):
    app = create_app(Settings(_env_file=None, account_local_http=True))
    url = f"/api/v1/organizations/{uuid4()}/{kind}"
    with TestClient(app) as client:
        result = client.get(url)
        assert result.status_code == 401
        assert result.headers["cache-control"] == "no-store"
        client.cookies.set("xs_owner_local", "a" * 43)

        class Denied:
            def run(self, *args):
                raise AccessDenied(403, "forbidden")

        app.state.business.get_store = lambda: Denied()
        assert client.get(url).status_code == 403

        def unavailable():
            raise ValueError("private database path")

        app.state.business.get_store = unavailable
        result = client.get(url)
        assert result.status_code == 503
        assert "private database" not in result.text


def test_projection_rejects_duplicate_query_and_whitelists(monkeypatch):
    from src.apis import intake_collections as routes

    org = uuid4()
    app = create_app(Settings(_env_file=None, account_local_http=True))

    class Store:
        def run(self, secret, selected, permission, proof, callback):
            assert str(selected) == str(org) and permission == "read"
            return callback(None, SimpleNamespace(organization_id=org))

    app.state.business.get_store = lambda: Store()
    monkeypatch.setattr(
        routes,
        "collect",
        lambda *args: dict(
            items=[
                dict(
                    id=uuid4(),
                    organization_id=org,
                    name="Synthetic",
                    state="staging",
                    created_at="2026-11-12T00:00:00Z",
                    storage_key="private",
                )
            ],
            next_cursor=None,
        ),
    )
    with TestClient(app) as client:
        client.cookies.set("xs_owner_local", "a" * 43)
        result = client.get(f"/api/v1/organizations/{org}/batches")
        assert result.status_code == 200
        assert "storage_key" not in result.text
        assert result.headers["cache-control"] == "no-store"
        assert (
            client.get(
                f"/api/v1/organizations/{org}/batches?limit=1&limit=2"
            ).status_code
            == 422
        )
