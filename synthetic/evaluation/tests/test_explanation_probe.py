"""The operational probe survives canonical private-storage ordering without oracle inputs."""

import json
import subprocess
from pathlib import Path


def test_recorded_json_preserves_context_and_explanation_failure_isolation():
    root = Path(__file__).resolve().parents[3]
    code = """
import sys,runpy,json,io
sys.path.insert(0,'agentic-workflow')
from tests.explanation.helpers import request
r=request()
v=dict(request_json=r.reconciliation_request.model_dump_json(),result=r.reconciliation_result.model_dump(mode='json'))
sys.stdin=io.TextIOWrapper(io.BytesIO(json.dumps(v,sort_keys=True).encode()))
runpy.run_path('scripts/evaluation_explanation_probe.py',run_name='probe_test')['main']()
"""
    result = subprocess.run(
        [str(root / "agentic-workflow/.venv/bin/python"), "-c", code],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    measured = json.loads(result.stdout)
    assert measured["method"] == "deterministic_fallback"
    assert measured["attempts"] == 2 and measured["retries"] == 1
    assert measured["structured_valid"] and measured["isolation_pass"]
