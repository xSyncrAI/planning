"""Business transport stays unavailable until the real 050 runner is installed."""

from fastapi.testclient import TestClient
from pydantic import SecretStr

from src.apis import create_app
from src.config import Settings


def test_v2_http_replay_conflict_versions_and_readiness():
    from src.contracts.business_transport import canonical, fingerprint
    from src.contracts.business_v2 import BusinessStatusV2
    from src.durable_store import Conflict
    from tests.integration.helpers import envelope

    request = envelope()

    class Store:
        ready = True
        retained = None

        def business_ready(self):
            return self.ready

        def business_enqueue(self, value):
            wire = canonical(value)
            if self.retained is not None and self.retained != wire:
                raise Conflict
            self.retained = wire
            return self.business_status(str(value.request.request_id))

        def business_status(self, identity):
            if identity != str(request.request.request_id):
                return None
            return BusinessStatusV2(
                request_id=request.request.request_id,
                state="queued",
                job_id=request.request.request_id,
                envelope_fingerprint=fingerprint(request),
                organization_id=request.request.organization_id,
                case_id=request.request.case_id,
            )

    app = create_app(Settings(_env_file=None))
    app.state.settings.durable_enabled = True
    app.state.settings.business_enabled = True
    app.state.durable_secret = SecretStr("a" * 64)
    with TestClient(app) as client:
        store = Store()
        app.state.durable_store = store
        auth = {"Authorization": "Bearer " + "a" * 64}
        path = "/internal/v1/business-runs"
        payload = request.model_dump(mode="json")
        first = client.post(path, headers=auth, json=payload)
        assert first.status_code == 202, first.text
        assert client.post(path, headers=auth, json=payload).json() == first.json()
        assert (
            client.get(
                path + "/" + str(request.request.request_id), headers=auth
            ).status_code
            == 200
        )
        changed = request.model_copy(update={"documents": request.documents[::-1]})
        assert (
            client.post(
                path, headers=auth, json=changed.model_dump(mode="json")
            ).status_code
            == 409
        )
        payload["transport_version"] = "durable-business-v1"
        assert client.post(path, headers=auth, json=payload).status_code == 422
        store.ready = False
        assert (
            client.get("/internal/v1/business-capability", headers=auth).json()[
                "available"
            ]
            is False
        )
        assert client.post(path, headers=auth, json=payload).status_code == 503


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


def test_v4_pdf_http_requires_specific_capability_and_preserves_identity():
    from src.contracts.business_transport import fingerprint
    from src.contracts.business_v4 import BusinessStatusV4
    from tests.extraction.broker_fixtures import fixture

    envelope, _ = fixture()

    class Store:
        available = False
        retained = None

        def business_ready(self):
            return True

        def matching_ready(self):
            return False

        def extraction_ready(self):
            return self.available

        def business_enqueue(self, value):
            self.retained = value
            return self.business_status(str(value.request.request_id))

        def business_status(self, identity):
            if identity != str(envelope.request.request_id):
                return None
            return BusinessStatusV4(
                request_id=envelope.request.request_id,
                state="queued",
                job_id=envelope.request.request_id,
                envelope_fingerprint=fingerprint(envelope),
                organization_id=envelope.request.organization_id,
                case_id=envelope.request.case_id,
            )

    app = create_app(Settings(_env_file=None))
    app.state.settings.durable_enabled = True
    app.state.settings.business_enabled = True
    app.state.durable_secret = SecretStr("a" * 64)
    with TestClient(app) as client:
        store = Store()
        app.state.durable_store = store
        auth = {"Authorization": "Bearer " + "a" * 64}
        path = "/internal/v1/business-runs"
        payload = envelope.model_dump(mode="json")
        assert client.post(path, headers=auth, json=payload).status_code == 503
        app.state.settings.extraction_enabled = True
        assert client.post(path, headers=auth, json=payload).status_code == 503
        assert store.retained is None
        store.available = True
        cap = client.get("/internal/v1/business-capability", headers=auth)
        assert (
            cap.status_code == 200
            and cap.json()["transport_version"] == "durable-business-v4"
        )
        first = client.post(path, headers=auth, json=payload)
        assert (
            first.status_code == 202
            and first.json()["transport_version"] == "durable-business-v4"
        )
        assert (
            client.get(
                path + "/" + str(envelope.request.request_id), headers=auth
            ).json()
            == first.json()
        )
        assert client.post(path, json=payload).status_code == 401
        payload["documents"][-1]["preparation_fingerprint"] = "0" * 64
        assert client.post(path, headers=auth, json=payload).status_code == 422
