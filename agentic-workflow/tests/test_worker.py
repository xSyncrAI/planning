import io
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.apis import create_app
from src.config import Settings
from src.contracts.demo import DemoRequest
from src.worker import main
from src.workflows.demo import DemoRunner

SERVICE_ROOT = Path(__file__).resolve().parents[1]


def invoke_worker(text):
    env = {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(("SYNCRAI_", "LANGSMITH_", "LANGCHAIN_"))
    }
    return subprocess.run(
        [sys.executable, "-m", "src.worker"],
        input=text,
        text=True,
        capture_output=True,
        cwd=SERVICE_ROOT,
        env=env,
        timeout=15,
    )


def test_worker_subprocess_matches_http(payload):
    process = invoke_worker(json.dumps(payload))
    assert process.returncode == 0
    assert len(process.stdout.splitlines()) == 1
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.post("/internal/v1/demo-runs", json=payload)
    assert json.loads(process.stdout) == response.json()


@pytest.mark.parametrize(
    "text",
    [
        "",
        "not JSON",
        "{}",
        '{"message":"PRIVATE"}',
        "[1,2]",
        '{"schema_version":"2.0","message":"PRIVATE"}',
    ],
)
def test_worker_invalid_input_subprocess(text):
    process = invoke_worker(text)
    assert process.returncode == 2
    assert process.stdout == ""
    assert process.stderr.strip() == "invalid_demo_request"


@pytest.mark.parametrize("failure", ["node", "result"])
def test_worker_failures_are_generic(monkeypatch, capsys, payload, failure):
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))

    def runner(request):
        if failure == "node":
            raise RuntimeError("PRIVATE " + request.message)
        return {"invalid": "PRIVATE"}

    assert main(runner) == 1
    output = capsys.readouterr()
    assert output.out == ""
    assert output.err.strip() == "demo_execution_failed"


def test_worker_uses_actual_runner(monkeypatch, capsys, payload):
    calls = []
    real = DemoRunner()

    def runner(request):
        calls.append(request)
        return real(request)

    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))
    assert main(runner) == 0
    assert calls == [DemoRequest.model_validate(payload)]
    result = json.loads(capsys.readouterr().out)
    assert result["normalized_message"] == "Hello xSyncrAI"
