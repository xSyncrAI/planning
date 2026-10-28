from uuid import UUID

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.apis import create_app
from src.config import Settings
from src.contracts.demo import DemoRequest, DemoResult
from src.workflows import demo


@pytest.mark.parametrize("message", ["x", "x" * 1000, "  Hi\t世界\n there  "])
def test_valid_message_boundaries(payload, message):
    request = DemoRequest.model_validate({**payload, "message": message})
    result = demo.execute_demo(request, demo.DemoRunner())
    assert result.normalized_message == " ".join(message.split())
    assert result.request_id == request.request_id


def test_required_contract_fields(payload):
    for name in payload:
        with pytest.raises(ValidationError):
            DemoRequest.model_validate(
                {key: value for key, value in payload.items() if key != name}
            )


def test_graph_executes_real_nodes_in_order(monkeypatch, payload):
    calls = []
    normalize = demo.normalize_message
    build = demo.build_result

    def recording_normalize(state):
        calls.append("normalize_message")
        return normalize(state)

    def recording_build(state):
        calls.append("build_result")
        return build(state)

    monkeypatch.setattr(demo, "normalize_message", recording_normalize)
    monkeypatch.setattr(demo, "build_result", recording_build)
    runner = demo.DemoRunner()
    result = demo.execute_demo(DemoRequest.model_validate(payload), runner)
    assert calls == ["normalize_message", "build_result"]
    assert list(result.steps) == calls
    assert result.normalized_message == "Hello xSyncrAI"


def test_repeated_execution_and_state_isolation(payload):
    runner = demo.DemoRunner()
    first = DemoRequest.model_validate(payload)
    result = demo.execute_demo(first, runner)
    other = DemoRequest.model_validate(
        {
            **payload,
            "request_id": "33bb6e17-6461-4c29-a5d5-19fcb1e56c20",
            "message": " Another  request ",
        }
    )
    second = demo.execute_demo(other, runner)
    assert second.normalized_message == "Another request"
    assert second.request_id != result.request_id
    assert len(second.steps) == 2
    assert demo.execute_demo(first, runner) == result


def test_http_result(payload):
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.post("/internal/v1/demo-runs", json=payload)
        assert client.post("/internal/v1/runs", json=payload).status_code == 404
    assert response.status_code == 200
    assert response.json() == {
        "schema_version": "1.0",
        "request_id": payload["request_id"],
        "workflow_version": "demo-v1",
        "status": "completed",
        "demo": True,
        "normalized_message": "Hello xSyncrAI",
        "steps": ["normalize_message", "build_result"],
    }
    DemoResult.model_validate(response.json())


@pytest.mark.parametrize(
    "changes",
    [
        {"schema_version": "2.0"},
        {"schema_version": 1.0},
        {"request_id": "bad-uuid"},
        {"request_id": None},
        {"message": 123},
        {"message": None},
        {"message": False},
        {"message": ""},
        {"message": " \t\n"},
        {"message": "x" * 1001},
        {"extra": "invalid"},
    ],
)
def test_http_invalid_input_does_not_run_graph(payload, changes):
    calls = []

    def runner(request):
        calls.append(request)
        raise AssertionError("Invalid requests must not execute")

    with TestClient(create_app(Settings(_env_file=None), runner=runner)) as client:
        response = client.post("/internal/v1/demo-runs", json={**payload, **changes})
    assert response.status_code == 422
    assert calls == []


@pytest.mark.parametrize("missing", ["schema_version", "request_id", "message"])
def test_http_missing_fields_do_not_run_graph(payload, missing):
    calls = []
    with TestClient(
        create_app(Settings(_env_file=None), runner=lambda r: calls.append(r))
    ) as client:
        response = client.post(
            "/internal/v1/demo-runs",
            json={k: v for k, v in payload.items() if k != missing},
        )
    assert response.status_code == 422
    assert calls == []


def test_http_node_failure_is_generic(monkeypatch, payload):
    def fail(state):
        raise RuntimeError("PRIVATE node failure " + state["message"])

    monkeypatch.setattr(demo, "normalize_message", fail)
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.post("/internal/v1/demo-runs", json=payload)
    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "demo_execution_failed", "request_id": payload["request_id"]}
    }
    assert "PRIVATE" not in response.text
    assert "message" not in response.text


@pytest.mark.parametrize(
    "problem", ["missing_field", "wrong_id", "wrong_order", "not_normalized"]
)
def test_invalid_graph_output_is_failure(payload, problem):
    valid = demo.DemoRunner()(DemoRequest.model_validate(payload))
    if problem == "missing_field":
        del valid["normalized_message"]
    elif problem == "wrong_id":
        valid["request_id"] = str(UUID(int=0))
    elif problem == "wrong_order":
        valid["steps"] = list(reversed(valid["steps"]))
    else:
        valid["normalized_message"] = " unnormalized "
    with TestClient(
        create_app(Settings(_env_file=None), runner=lambda _: valid)
    ) as client:
        response = client.post("/internal/v1/demo-runs", json=payload)
    assert response.status_code == 500
    assert response.json()["error"]["code"] == "demo_execution_failed"
