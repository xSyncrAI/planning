"""Wire metadata and request-local transport correlation."""

import asyncio
from uuid import UUID, uuid4

import httpx
import pytest
from fastapi.testclient import TestClient

from src.apis import create_app
from src.config import Settings


def factory():
    return create_app(Settings(_env_file=None))


@pytest.mark.parametrize("path", ["/health", "/health/live"])
@pytest.mark.parametrize(
    "headers",
    [
        [],
        [("X-Correlation-ID", "invalid")],
        [("X-Correlation-ID", str(uuid4())), ("X-Correlation-ID", str(uuid4()))],
    ],
)
def test_generates_safe_header(path, headers):
    with TestClient(factory()) as client:
        r = client.get(path, headers=headers)
        assert str(UUID(r.headers["X-Correlation-ID"])) == r.headers["X-Correlation-ID"]
        assert r.json() == {"status": "ok"}


def test_validation_and_openapi():
    trace = str(uuid4())
    with TestClient(factory()) as client:
        r = client.post(DEMO_PATH, json={}, headers={"X-Correlation-ID": trace})
        assert r.status_code == 422 and "detail" in r.json()
        assert r.headers["X-Correlation-ID"] == trace
        schema = client.get("/openapi.json").json()
        operation = schema["paths"][DEMO_PATH]["post"]
        for status in EXPECTED_STATUSES:
            assert (
                "schema"
                in operation["responses"][status]["content"]["application/json"]
            )
            assert "X-Correlation-ID" in operation["responses"][status]["headers"]


def test_concurrent_requests_do_not_share_correlation():
    async def run():
        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=factory()), base_url="http://test"
        ) as client:
            traces = [str(uuid4()) for _ in range(10)]
            results = await asyncio.gather(
                *(
                    client.get("/health", headers={"X-Correlation-ID": t})
                    for t in traces
                )
            )
            assert [r.headers["X-Correlation-ID"] for r in results] == traces

    asyncio.run(run())


DEMO_PATH = "/internal/v1/demo-runs"
EXPECTED_STATUSES = ["200", "422", "500"]


def test_swagger_example_matches_the_actual_result_contract():
    from src.contracts.demo import DemoResult

    with TestClient(factory()) as client:
        operation = client.get("/openapi.json").json()["paths"][DEMO_PATH]["post"]
        example = operation["responses"]["200"]["content"]["application/json"][
            "example"
        ]
        assert DemoResult.model_validate(example).steps == (
            "normalize_message",
            "build_result",
        )
