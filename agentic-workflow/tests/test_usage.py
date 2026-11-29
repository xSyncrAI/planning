"""Internal usage reads require service authentication and expose only totals."""

from types import SimpleNamespace
from uuid import uuid4

from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.apis import create_app
from src.config import Settings


def test_usage_authentication_and_projection():
    app = create_app(Settings(_env_file=None, environment="test"))
    org, batch = uuid4(), uuid4()
    counts = dict(
        call_count=0,
        unconfirmed_calls=0,
        unknown_usage_calls=0,
        input_tokens=0,
        output_tokens=0,
    )

    def operation(sql, **params):
        assert params == dict(org=org, batch=batch)
        return dict(
            organization_id=str(org),
            batch_id=str(batch),
            total_tokens=0,
            stages=[
                dict(stage=s, **counts)
                for s in ("extraction", "matching", "explanation")
            ],
            **counts,
        )

    app.state.settings = app.state.settings.model_copy(update={"durable_enabled": True})
    app.state.durable_secret = SecretStr("a" * 64)
    app.state.durable_store = SimpleNamespace(operation=operation)
    with TestClient(app) as client:
        url = f"/internal/v1/organizations/{org}/batches/{batch}/ai-usage"
        assert client.get(url).status_code == 401
        response = client.get(url, headers={"Authorization": "Bearer " + "a" * 64})
        assert response.status_code == 200 and response.json()["call_count"] == 0
        app.state.durable_store = None
        assert (
            client.get(url, headers={"Authorization": "Bearer " + "a" * 64}).status_code
            == 503
        )
