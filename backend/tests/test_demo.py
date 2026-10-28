import asyncio
from contextlib import asynccontextmanager
from uuid import uuid4

import httpx
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.apis import create_app
from src.clients.workflow import WorkflowFailure, execute_demo
from src.config import Settings
from src.contracts.demo import DemoRequest

PAYLOAD = {
    "schema_version": "1.0",
    "request_id": "526d8384-f5ab-4c27-99d3-e4cdf76cce9b",
    "message": "  Hello   xSyncrAI  ",
}


@pytest.fixture(autouse=True)
def isolated_environment(monkeypatch, tmp_path):
    for key in (
        "SYNCRAI_APP_NAME",
        "SYNCRAI_ENVIRONMENT",
        "SYNCRAI_DEBUG",
        "SYNCRAI_WORKFLOW_BASE_URL",
        "SYNCRAI_WORKFLOW_TIMEOUT_SECONDS",
    ):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.chdir(tmp_path)


def result(payload=PAYLOAD):
    return {
        "schema_version": "1.0",
        "request_id": payload["request_id"],
        "workflow_version": "demo-v1",
        "status": "completed",
        "demo": True,
        "normalized_message": "Hello xSyncrAI",
        "steps": ["normalize_message", "build_result"],
    }


def make_app(handler):
    return create_app(
        Settings(_env_file=None), workflow_transport=httpx.MockTransport(handler)
    )


def test_success_and_lifecycle():
    calls = []

    def upstream(request):
        import json

        calls.append(request)
        assert json.loads(request.content) == PAYLOAD
        assert request.method == "POST"
        assert str(request.url) == "http://127.0.0.1:8001/internal/v1/demo-runs"
        return httpx.Response(200, json=result())

    app = make_app(upstream)
    with TestClient(app) as client:
        connection = app.state.workflow_client
        assert not connection.is_closed
        response = client.post("/api/v1/demo-runs", json=PAYLOAD)
        assert response.status_code == 200
        assert response.json() == result()
        assert "/api/v1/demo-runs" in client.get("/openapi.json").json()["paths"]
    assert connection.is_closed
    assert len(calls) == 1


@pytest.mark.parametrize(
    "change",
    [
        {"message": ""},
        {"message": "  \n "},
        {"message": 42},
        {"message": "x" * 1001},
        {"message": None},
        {"schema_version": "2.0"},
        {"request_id": "invalid"},
        {"unknown": True},
    ],
)
def test_invalid_inputs_never_dispatch(change):
    def upstream(request):
        pytest.fail("Invalid requests must not reach the workflow")

    with TestClient(make_app(upstream)) as client:
        assert (
            client.post("/api/v1/demo-runs", json=PAYLOAD | change).status_code == 422
        )


@pytest.mark.parametrize("missing", PAYLOAD)
def test_missing_fields(missing):
    with TestClient(make_app(lambda _: pytest.fail("Unexpected dispatch"))) as client:
        body = {k: v for k, v in PAYLOAD.items() if k != missing}
        assert client.post("/api/v1/demo-runs", json=body).status_code == 422


@pytest.mark.parametrize("message", ["x", "x" * 1000])
def test_message_boundaries(message):
    assert DemoRequest.model_validate(PAYLOAD | {"message": message}).message == message


@pytest.mark.parametrize(
    "response",
    [
        httpx.Response(200, content=b"not json"),
        httpx.Response(200, json=result() | {"request_id": str(uuid4())}),
        httpx.Response(200, json=result() | {"normalized_message": "Wrong content"}),
        httpx.Response(200, json=result() | {"normalized_message": " Hello xSyncrAI"}),
        httpx.Response(200, json=result() | {"schema_version": "2.0"}),
        httpx.Response(200, json=result() | {"demo": False}),
        httpx.Response(200, json=result() | {"steps": ["build_result"]}),
        httpx.Response(200, json=result() | {"extra": 1}),
        httpx.Response(200, content=b"x" * (64 * 1024 + 1)),
    ],
)
def test_invalid_response_is_not_success(response):
    with TestClient(make_app(lambda _: response)) as client:
        actual = client.post("/api/v1/demo-runs", json=PAYLOAD)
    assert actual.status_code == 502
    assert actual.json() == {
        "error": {
            "code": "workflow_invalid_response",
            "request_id": PAYLOAD["request_id"],
        }
    }


@pytest.mark.parametrize("status", [302, 422, 500])
def test_upstream_errors_are_generic_and_not_retried(status):
    calls = []

    def upstream(request):
        calls.append(request)
        return httpx.Response(
            status,
            text="secret message and upstream address",
            headers={"Location": "/"},
        )

    with TestClient(make_app(upstream)) as client:
        response = client.post("/api/v1/demo-runs", json=PAYLOAD)
    assert len(calls) == 1
    assert response.status_code == 502
    assert response.json() == {
        "error": {"code": "workflow_failed", "request_id": PAYLOAD["request_id"]}
    }


@pytest.mark.parametrize(
    "error,status,code",
    [
        (httpx.ConnectError("private URL"), 503, "workflow_unavailable"),
        (httpx.ReadError("private input"), 503, "workflow_unavailable"),
        (httpx.ReadTimeout("private input"), 504, "workflow_timeout"),
        (httpx.DecodingError("private data"), 502, "workflow_invalid_response"),
    ],
)
def test_transport_failures_and_independent_health(error, status, code):
    def upstream(request):
        raise error

    with TestClient(make_app(upstream)) as client:
        assert client.get("/health").json() == {"status": "ok"}
        assert client.get("/health/live").status_code == 200
        response = client.post("/api/v1/demo-runs", json=PAYLOAD)
    assert response.status_code == status
    assert response.json() == {
        "error": {"code": code, "request_id": PAYLOAD["request_id"]}
    }


def test_overall_deadline_is_mapped_without_sleep():
    @asynccontextmanager
    async def expired(seconds):
        assert seconds == 5.0
        raise TimeoutError("private")
        yield  # pragma: no cover

    async def run():
        async with httpx.AsyncClient(
            base_url="http://127.0.0.1:8001",
            transport=httpx.MockTransport(lambda _: pytest.fail("Deadline expired")),
        ) as client:
            with pytest.raises(WorkflowFailure) as exc:
                await execute_demo(
                    DemoRequest.model_validate(PAYLOAD), client, 5.0, deadline=expired
                )
            assert (exc.value.status, exc.value.code) == (504, "workflow_timeout")

    asyncio.run(run())


@pytest.mark.parametrize(
    "url",
    [
        "ftp://localhost",
        "http:///missing",
        "http://user:pass@localhost",
        "http://localhost/path",
        "http://localhost?x=1",
        "http://localhost#x",
        "http://localhost:0",
        "http://localhost:bad",
        "http://localhost:65536",
    ],
)
def test_invalid_workflow_target(url):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, workflow_base_url=url)


@pytest.mark.parametrize("seconds", [0, -1, float("inf"), float("nan")])
def test_invalid_timeout(seconds):
    with pytest.raises(ValidationError):
        Settings(_env_file=None, workflow_timeout_seconds=seconds)


def test_configuration_precedence(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "SYNCRAI_WORKFLOW_BASE_URL=http://127.0.0.1:8002\n"
        "SYNCRAI_WORKFLOW_TIMEOUT_SECONDS=2\n"
    )
    monkeypatch.setenv("SYNCRAI_WORKFLOW_TIMEOUT_SECONDS", "3")
    settings = Settings()
    assert settings.workflow_base_url == "http://127.0.0.1:8002"
    assert settings.workflow_timeout_seconds == 3
