import json
import tempfile
from pathlib import Path

import pytest

from src import pdf_preparation as module
from src.contracts.business_transport import fingerprint
from src.structured_evidence import AdapterFailure


def prepared():
    candidate = (
        Path(__file__).resolve().parents[1]
        / "contracts/candidates/pdf-v4-1/submission.json"
    )
    return json.loads(candidate.read_text())["documents"][-1]["preparation"]


def child(monkeypatch, tmp_path, code):
    script = tmp_path / "child.py"
    script.write_text(code)
    monkeypatch.setattr(module, "CHILD", script)
    monkeypatch.setattr(module.sys, "platform", "linux")


def invoke(timeout=15):
    with tempfile.TemporaryFile() as source:
        source.write(b"synthetic input")
        return module.prepare(source, timeout)


def test_parent_accepts_only_closed_structure_with_scrubbed_environment(
    monkeypatch, tmp_path
):
    value = prepared()
    child(
        monkeypatch,
        tmp_path,
        "import os,sys\nassert 'OPENAI_API_KEY' not in os.environ\n"
        "assert 'DATABASE_URL' not in os.environ\nsys.stdout.write("
        + repr(json.dumps(value))
        + ")\n",
    )
    monkeypatch.setenv("OPENAI_API_KEY", "credential-canary")
    structure, digest = invoke()
    assert structure == value and digest == fingerprint(value)


@pytest.mark.parametrize(
    "value,reason",
    [
        ({"error": "unsupported_layout"}, "unsupported_layout"),
        ({"error": "private-canary"}, "pdf_preparation_failed"),
        ({"anything": "else"}, "pdf_preparation_failed"),
        (None, "pdf_preparation_failed"),
    ],
)
def test_parent_rejects_errors_and_invalid_output(monkeypatch, tmp_path, value, reason):
    child(
        monkeypatch,
        tmp_path,
        "import sys\nsys.stdout.write(" + repr(json.dumps(value)) + ")",
    )
    with pytest.raises(AdapterFailure) as error:
        invoke()
    assert error.value.reason == reason and "canary" not in str(error.value)


def test_timeout_stops_and_reaps_child(monkeypatch, tmp_path):
    child(monkeypatch, tmp_path, "import time\ntime.sleep(30)")
    original = module.subprocess.Popen
    processes = []

    def track(*args, **kwargs):
        p = original(*args, **kwargs)
        processes.append(p)
        return p

    monkeypatch.setattr(module.subprocess, "Popen", track)
    with pytest.raises(AdapterFailure, match="pdf_preparation_resource_limit"):
        invoke(0.03)
    assert processes and processes[0].poll() is not None


def test_oversized_output_is_not_partially_accepted(monkeypatch, tmp_path):
    child(monkeypatch, tmp_path, "import sys\nsys.stdout.write('x'*300000)")
    with pytest.raises(AdapterFailure, match="pdf_preparation_resource_limit"):
        invoke()


def test_unsupported_host_fails_without_starting_child(monkeypatch):
    monkeypatch.setattr(module.sys, "platform", "darwin")
    with pytest.raises(AdapterFailure, match="pdf_preparation_unavailable"):
        invoke()
