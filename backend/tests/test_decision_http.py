import json
from unittest.mock import Mock, patch
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from src.apis import create_app
from src.authorization import Principal
from src.config import Settings
from src.decision_models import BODY_LIMIT


def setup(role="owner"):
    org, case, actor = uuid4(), uuid4(), uuid4()
    app = create_app(Settings(_env_file=None, account_local_http=True))
    store = Mock()
    store.run.side_effect = lambda s, o, permission, proof, callback, **kw: callback(
        Mock(), Principal(actor, org, role)
    )
    app.state.business.get_store = Mock(return_value=store)
    body = dict(
        kind="request_more",
        expected_case_version="1",
        idempotency_key="test",
        rationale="Please supply synthetic supporting evidence.",
        authority_basis="Owner synthetic review",
        scopes=[],
        provenance_ids=[],
    )
    receipt = dict(
        decision_id=str(uuid4()),
        case_id=str(case),
        actor_id=str(actor),
        kind=body["kind"],
        rationale=body["rationale"],
        authority_basis=body["authority_basis"],
        scopes=[],
        provenance_ids=[],
        created_at="2026-11-24T12:00:00Z",
        expected_case_version="1",
        resulting_case_version="2",
        committed_state=dict(
            processing="completed",
            analysis_freshness="current",
            current_outcome="awaiting_review",
            last_accepted_outcome="awaiting_review",
            can_close=False,
        ),
    )
    path = f"/api/v1/organizations/{org}/cases/{case}/decisions"
    headers = {
        "Origin": app.state.settings.account_trusted_origins[0],
        "X-CSRF-Token": "a" * 43,
    }
    return app, store, body, receipt, path, headers


def test_protected_post_and_exact_wire_receipt():
    app, store, body, receipt, path, headers = setup()
    with (
        patch("src.apis.case_decisions.get_case"),
        patch("src.case_decisions.apply", return_value=receipt) as publish,
        TestClient(app) as client,
    ):
        assert client.post(path, json=body, headers=headers).status_code == 401
        client.cookies.set("xs_owner_local", "a" * 43)
        assert client.post(path, json=body).status_code == 403
        response = client.post(path, json=body, headers=headers)
        assert response.status_code == 200, response.text
        assert response.json() == receipt
        assert response.headers["cache-control"] == "no-store"
        assert publish.call_count == 1
        assert store.run.call_args.args[2] == "write"


@pytest.mark.parametrize("role", ["reviewer", "viewer"])
def test_general_write_role_does_not_grant_decision_authority(role):
    app, _, body, receipt, path, headers = setup(role)
    with (
        patch("src.apis.case_decisions.get_case"),
        patch("src.case_decisions.apply", return_value=receipt) as publish,
        TestClient(app) as client,
    ):
        client.cookies.set("xs_owner_local", "a" * 43)
        assert client.post(path, json=body, headers=headers).status_code == 403
        publish.assert_not_called()


@pytest.mark.parametrize(
    "raw,status",
    [
        (b'{"kind":"reject","kind":"resolve"}', 422),
        (b" " * (BODY_LIMIT + 1), 413),
        (b"{}", 422),
    ],
)
def test_invalid_body_does_not_publish(raw, status):
    app, _, _, _, path, headers = setup()
    with (
        patch("src.apis.case_decisions.get_case"),
        patch("src.case_decisions.apply") as publish,
        TestClient(app) as client,
    ):
        client.cookies.set("xs_owner_local", "a" * 43)
        response = client.post(
            path, content=raw, headers=headers | {"Content-Type": "application/json"}
        )
        assert response.status_code == status, response.text
        publish.assert_not_called()


def test_openapi_exposes_bounded_protected_decisions():
    app, *_ = setup()
    schema = app.openapi()
    paths = {
        p: v
        for p, v in schema["paths"].items()
        if "/decision" in p and "/runs/" not in p
    }
    assert len(paths) == 3
    post = next(v["post"] for v in paths.values() if "post" in v)
    body = post["requestBody"]["content"]["application/json"]["schema"]
    assert body["additionalProperties"] is False
    assert body["properties"]["scopes"]["maxItems"] == 100
    assert body["properties"]["provenance_ids"]["maxItems"] == 32
    assert "actor_id" not in body["properties"]
    assert "$ref" not in json.dumps(body)
    assert {"401", "403", "404", "409", "422", "503"} <= set(post["responses"])
    assert post["security"] == [{"OwnerCookie": []}]
