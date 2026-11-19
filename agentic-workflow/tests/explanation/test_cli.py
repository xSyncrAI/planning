import io
import json
import subprocess
import sys
from pathlib import Path

import pytest

from src.explanation_worker import read_request
from tests.explanation.helpers import request

ROOT = Path(__file__).resolve().parents[2]


def test_command_examples():
    for file in sorted((ROOT / "examples/explanation").glob("*-request.json")):
        run = subprocess.run(
            [sys.executable, "-m", "src.explanation_worker"],
            input=file.read_bytes(),
            capture_output=True,
            cwd=ROOT,
        )
        assert run.returncode == 0, run.stderr
        result = json.loads(run.stdout)
        assert result["method"] == "deterministic" and result["attempts"] == []
        assert result["production_eligible"] is False and result["sentences"]


def test_invalid_sanitized_and_no_stdout():
    for raw in (b"private-secret", b"{}"):
        run = subprocess.run(
            [sys.executable, "-m", "src.explanation_worker"],
            input=raw,
            capture_output=True,
            cwd=ROOT,
        )
        assert (
            run.returncode == 2
            and not run.stdout
            and b"private-secret" not in run.stderr
        )
    data = request().model_dump(mode="json")
    data["reconciliation_result"]["checks"][0]["compared"] = {
        "invented": "private-secret"
    }
    run = subprocess.run(
        [sys.executable, "-m", "src.explanation_worker"],
        input=json.dumps(data).encode(),
        capture_output=True,
        cwd=ROOT,
    )
    assert (
        run.returncode == 1 and not run.stdout and b"private-secret" not in run.stderr
    )


def test_input_limit(monkeypatch):
    import src.explanation_worker as worker

    monkeypatch.setattr(worker, "MAX_BYTES", 2)
    with pytest.raises(ValueError):
        read_request(io.BytesIO(b"123"))
