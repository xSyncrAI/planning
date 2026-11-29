"""Usage transport validates scope and rechecks access after the remote read."""

from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import httpx
import pytest

from src.apis import usage
from src.authorization import AccessDenied
from src.contracts.usage import BatchUsage


def test_owner_route_requires_session_and_returns_scoped_no_store_totals(monkeypatch):
    from unittest.mock import Mock

    from fastapi.testclient import TestClient

    from src.apis import create_app
    from src.config import Settings

    org, batch = uuid4(), uuid4()
    transport = httpx.MockTransport(
        lambda r: httpx.Response(200, json=value(org, batch))
    )
    app = create_app(
        Settings(_env_file=None, environment="test", account_local_http=True),
        workflow_transport=transport,
    )
    app.state.settings = app.state.settings.model_copy(
        update={"usage_service_secret_file": "private"}
    )
    store = Mock()
    store.run.side_effect = lambda s, o, p, proof, callback: callback(
        None, SimpleNamespace(organization_id=org)
    )
    app.state.business.get_store = Mock(return_value=store)
    monkeypatch.setattr(usage, "secret", lambda path: "a" * 64)
    monkeypatch.setattr(usage.intake, "batch", lambda c, p, bid, **kw: {"id": batch})
    with TestClient(app) as client:
        path = f"/api/v1/organizations/{org}/batches/{batch}/ai-usage"
        assert client.get(path).status_code == 401
        result = client.get(path, headers={"Cookie": "xs_owner_local=" + "a" * 43})
        assert result.status_code == 200 and result.json()["batch_id"] == str(batch)
        assert result.headers["cache-control"] == "no-store"
    assert store.run.call_count == 2


@pytest.fixture
def anyio_backend():
    return "asyncio"


def value(org, batch):
    counts = dict(
        call_count=0,
        unconfirmed_calls=0,
        unknown_usage_calls=0,
        input_tokens=0,
        output_tokens=0,
    )
    return dict(
        organization_id=str(org),
        batch_id=str(batch),
        total_tokens=0,
        stages=[
            dict(stage=s, **counts) for s in ("extraction", "matching", "explanation")
        ],
        **counts,
    )


@pytest.mark.anyio
async def test_usage_validates_scope_and_reauthorizes(monkeypatch):
    org, batch = uuid4(), uuid4()
    monkeypatch.setattr(usage, "secret", lambda path: "a" * 64)
    run = AsyncMock()
    for foreign in (False, True):

        async def handle(request, foreign=foreign):
            assert request.headers["authorization"] == "Bearer " + "a" * 64
            return httpx.Response(200, json=value(uuid4() if foreign else org, batch))

        async with httpx.AsyncClient(
            transport=httpx.MockTransport(handle), base_url="http://workflow"
        ) as client:
            request = SimpleNamespace(
                app=SimpleNamespace(
                    state=SimpleNamespace(
                        settings=SimpleNamespace(
                            sync_enabled=False, usage_service_secret_file="private"
                        ),
                        workflow_client=client,
                    )
                )
            )
            if foreign:
                with pytest.raises(AccessDenied):
                    await usage.transfer(request, run, (org, batch))
            else:
                result = await usage.transfer(request, run, (org, batch))
                assert result["total_tokens"] == 0
    run.assert_awaited_once()


@pytest.mark.anyio
async def test_access_revoked_after_usage_read(monkeypatch):
    org, batch = uuid4(), uuid4()
    monkeypatch.setattr(usage, "secret", lambda path: "a" * 64)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(
            lambda r: httpx.Response(200, json=value(org, batch))
        ),
        base_url="http://workflow",
    ) as client:
        request = SimpleNamespace(
            app=SimpleNamespace(
                state=SimpleNamespace(
                    settings=SimpleNamespace(
                        sync_enabled=False, usage_service_secret_file="private"
                    ),
                    workflow_client=client,
                )
            )
        )
        with pytest.raises(AccessDenied) as caught:
            await usage.transfer(
                request,
                AsyncMock(side_effect=AccessDenied(403, "forbidden")),
                (org, batch),
            )
        assert caught.value.status == 403


def test_usage_contract_rejects_inconsistent_totals():
    payload = value(uuid4(), uuid4())
    payload["call_count"] = 1
    with pytest.raises(ValueError):
        BatchUsage.model_validate_json(__import__("json").dumps(payload))
