from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from starlette.datastructures import QueryParams

from src.apis import create_app
from src.authorization import AccessDenied
from src.config import Settings
from src.evaluation import list_runs


@pytest.mark.parametrize(
    "query",
    [
        "limit=0",
        "limit=101",
        "limit=1&limit=2",
        "cursor=",
        "cursor=bad",
        "cursor=bnVsbA",
        "cursor=W10",
        "x=1",
    ],
)
def test_invalid_discovery_queries_do_not_reach_database(query):
    request = SimpleNamespace(query_params=QueryParams(query))
    with pytest.raises(AccessDenied) as error:
        list_runs(request, None, SimpleNamespace(organization_id=uuid4()))
    assert error.value.status == 422


def test_routes_are_classified_and_dependency_failure_is_not_empty_success():
    app = create_app(Settings(_env_file=None))
    with TestClient(app) as c:
        for suffix in ("evaluations", "evaluations/" + str(uuid4())):
            r = c.get(f"/api/v1/organizations/{uuid4()}/" + suffix)
            assert r.status_code in (401, 503)
            assert "items" not in r.json()
            assert r.headers["cache-control"] == "no-store"
    doc = app.openapi()
    op = doc["paths"]["/api/v1/organizations/{organization_id}/evaluations/{run_id}"][
        "get"
    ]
    assert {p["name"] for p in op["parameters"] if p["in"] == "path"} == {
        "organization_id",
        "run_id",
    }
    assert op["security"] == [{"OwnerCookie": []}]


def test_cross_organization_cursor_rejected_before_database():
    import base64
    import json

    cursor = base64.urlsafe_b64encode(
        json.dumps(
            dict(
                org=str(uuid4()),
                published=datetime.now(UTC).isoformat(),
                run=str(uuid4()),
            )
        ).encode()
    ).decode()
    with pytest.raises(AccessDenied) as error:
        list_runs(
            SimpleNamespace(query_params=QueryParams(dict(cursor=cursor))),
            None,
            SimpleNamespace(organization_id=uuid4()),
        )
    assert error.value.status == 422
