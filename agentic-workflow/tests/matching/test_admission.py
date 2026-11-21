"""Live wire admission is explicit and unavailable until a capable worker exists."""

from uuid import uuid4

from fastapi.testclient import TestClient

from src.apis import create_app
from src.config import Settings
from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v3 import BusinessStatusV3
from tests.matching.test_broker import request


def test_live_admission_requires_matching_worker_and_preserves_frozen_bytes(
    monkeypatch,
):
    from src.apis import business_runs

    async def authorized(_):
        return None

    async def ready(_):
        return True

    monkeypatch.setattr(business_runs, "authorize", authorized)
    monkeypatch.setattr(business_runs, "business_ready", ready)

    class Store:
        available = False
        payloads = []

        def matching_ready(self):
            return self.available

        def business_enqueue(self, env):
            self.payloads.append(canonical(env))
            return BusinessStatusV3.model_validate_json(
                canonical(
                    dict(
                        request_id=str(env.request.request_id),
                        job_id=str(uuid4()),
                        organization_id=str(env.request.organization_id),
                        case_id=str(env.request.case_id),
                        envelope_fingerprint=fingerprint(env),
                        state="queued",
                    )
                )
            )

    app = create_app(Settings(_env_file=None))
    store = Store()
    app.state.durable_store = store
    value = request().model_dump(mode="json")
    with TestClient(app) as client:
        rejected = client.post("/internal/v1/business-runs", json=value)
        assert rejected.status_code == 503 and not store.payloads
        store.available = True
        accepted = client.post("/internal/v1/business-runs", json=value)
        assert (
            accepted.status_code == 202
            and accepted.json()["transport_version"] == "durable-business-v3"
        )
        assert store.payloads == [canonical(value)]
        invalid = {**value, "OPENAI_API_KEY": "must-not-enter-wire"}
        assert (
            client.post("/internal/v1/business-runs", json=invalid).status_code == 422
        )
        assert len(store.payloads) == 1
