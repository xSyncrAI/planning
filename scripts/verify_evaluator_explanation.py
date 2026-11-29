"""Replay only a retained development reconciliation through the Linux explanation probe."""

import argparse
import json
import subprocess
from pathlib import Path
from uuid import uuid4

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.ledger import Ledger
from synthetic.evaluation.private import PrivateStore, canonical


def run(root):
    store = PrivateStore(root)
    frozen = store.read("frozen.json")
    if frozen["config"]["cohort"] != "development":
        raise EvaluationError("development_only_verification")
    rows = Ledger(store, frozen).snapshot()["executions"]
    source = next(r for r in rows if r["plan"].get("probe_id") == "unaffected")
    value = source["observation"]["stages"]["reconciliation"]
    image = store.read("environment.json")["images"]["workflow-worker"]
    script = Path(__file__).with_name("evaluation_explanation_probe.py")
    command = "import sys,runpy;sys.path.insert(0,'/app');runpy.run_path('/app/probe.py',run_name='recorded_probe')['main']()"
    result = subprocess.run(
        [
            "docker",
            "run",
            "--rm",
            "-i",
            "--network",
            "none",
            "--read-only",
            "--tmpfs",
            "/tmp:rw,noexec,nosuid,size=256m",
            "--cap-drop",
            "ALL",
            "--security-opt",
            "no-new-privileges",
            "--mount",
            f"type=bind,src={script},dst=/app/probe.py,readonly",
            image,
            "python",
            "-I",
            "-c",
            command,
        ],
        input=canonical(value),
        capture_output=True,
        timeout=90,
        check=False,
    )
    store.write(
        "explanation-replay-" + uuid4().hex + ".json",
        {
            "returncode": result.returncode,
            "stdout": result.stdout.decode(),
            "stderr": result.stderr.decode(),
        },
    )
    if result.returncode:
        raise EvaluationError("explanation_replay_failed")
    measured = json.loads(result.stdout)
    assert measured["isolation_pass"] and measured["retries"] == 1
    print("PASS 064 retained development Linux explanation fallback")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-root", required=True)
    try:
        run(parser.parse_args().run_root)
    except Exception:  # noqa: BLE001 - private diagnostics are never printed
        raise SystemExit(
            "FAIL 064 explanation replay; diagnostics retained privately"
        ) from None
