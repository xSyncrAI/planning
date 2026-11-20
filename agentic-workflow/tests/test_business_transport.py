"""Business transport stays unavailable until the real 050 runner is installed."""

from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.apis import create_app
from src.config import Settings


def test_disabled_business_capability_does_not_enable_skeleton():
    app = create_app(Settings(_env_file=None))
    with TestClient(app) as client:
        for method, path in [
            ("get", "/internal/v1/business-capability"),
            ("post", "/internal/v1/business-runs"),
            ("get", "/internal/v1/business-runs/test"),
        ]:
            response = getattr(client, method)(path)
            assert response.status_code == 503
        assert client.get("/health/live").status_code == 200


def test_business_authentication_and_unavailable_contract():
    app = create_app(Settings(_env_file=None))
    # Isolate HTTP authentication/capability without provisioning a database/runner.
    app.state.settings.durable_enabled = True
    app.state.durable_secret = SecretStr("a" * 64)
    with TestClient(app) as client:
        assert client.get("/internal/v1/business-capability").status_code == 401
        auth = {"Authorization": "Bearer " + "a" * 64}
        result = client.get("/internal/v1/business-capability", headers=auth)
        assert result.status_code == 200 and result.json()["available"] is False
        response = client.post("/internal/v1/business-runs", headers=auth, json={})
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "business_pipeline_unavailable"
