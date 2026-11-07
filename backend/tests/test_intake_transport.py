from uuid import uuid4

from fastapi.testclient import TestClient

from src.access_policy import inventory
from src.apis import create_app
from src.config import Settings


def test_upload_denial_does_not_consume_body_or_create_runtime(tmp_path):
    app = create_app(
        Settings(_env_file=None, intake_quarantine_root=str(tmp_path.resolve()))
    )
    consumed = []

    def chunks():
        consumed.append(True)
        yield b"must not spool"

    with TestClient(app) as client:
        response = client.post(
            f"/api/v1/organizations/{uuid4()}/batches/{uuid4()}/documents",
            content=chunks(),
            headers={
                "Content-Type": "multipart/form-data; boundary=x",
                "Idempotency-Key": "key",
            },
        )
        assert response.status_code == 401
        assert response.headers["cache-control"] == "no-store"
        assert not consumed
        assert app.state.business.store is None
        assert list(tmp_path.iterdir()) == []
        assert all(p for path, p in inventory(app))
