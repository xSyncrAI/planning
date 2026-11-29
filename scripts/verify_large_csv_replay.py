"""Replay retained synthetic CSV receipts twice in isolated Linux children."""

import argparse
import json
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from src.contracts.business_transport import MAX_OUTPUT, canonical
from src.contracts.large_csv import BatchOutcome, BatchSnapshot, MatchingReceipt


@contextmanager
def owned_container():
    name = "xs-csv-replay-" + uuid4().hex
    try:
        yield name
    finally:
        subprocess.run(
            ["docker", "rm", "-f", name],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
            timeout=20,
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, required=True)
    parser.add_argument("--receipts", type=Path, required=True)
    parser.add_argument("--outcome", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    snapshot = BatchSnapshot.model_validate_json(args.snapshot.read_bytes())
    receipts = [
        MatchingReceipt.model_validate_json(canonical(r))
        for r in json.loads(args.receipts.read_bytes())
    ]
    outcome = BatchOutcome.model_validate_json(args.outcome.read_bytes())
    outcome.verify_membership(snapshot, receipts)
    expected = json.loads(outcome.result_json)
    raw = (
        canonical(snapshot) + "\n" + canonical(receipts_as_json(receipts)) + "\n"
    ).encode()
    image = subprocess.check_output(
        [
            "docker",
            "image",
            "inspect",
            "xsyncrai-demo-workflow-worker:latest",
            "--format",
            "{{.Id}}",
        ],
        text=True,
    ).strip()
    durations = []
    for _ in range(2):
        started = time.monotonic()
        with owned_container() as name, tempfile.TemporaryFile() as output:
            subprocess.run(
                [
                    "docker",
                    "run",
                    "--rm",
                    "--name",
                    name,
                    "--network",
                    "none",
                    "--read-only",
                    "--cap-drop",
                    "ALL",
                    "--security-opt",
                    "no-new-privileges",
                    "-i",
                    "--mount",
                    f"type=bind,src={ROOT / 'agentic-workflow/src'},dst=/app/src,readonly",
                    "--entrypoint",
                    "python",
                    image,
                    "-m",
                    "src.csv_reconcile_child",
                ],
                input=raw,
                stdout=output,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=180,
            )
            size = output.tell()
            assert size <= MAX_OUTPUT
            output.seek(0)
            actual = json.load(output)
        assert actual.get("kind") == "completed", {
            k: actual.get(k) for k in ("kind", "code", "failure_type")
        }
        assert actual["result"] == expected, (
            "independent source replay changed the result"
        )
        durations.append(round(time.monotonic() - started, 2))
    assert sum(durations) < 180, durations
    report = {
        "platform": "Linux isolated children; current source mounted read-only",
        "cases": len(outcome.case_ids),
        "independent_replay_seconds": durations,
        "combined_seconds": round(sum(durations), 2),
        "exact_result_equality": True,
        "provider_calls": 0,
        "networking": "none",
        "child_address_space_mib": 1024,
        "execution_limit_seconds": 180,
    }
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(
        "PASS two independent exact CSV replays:",
        len(outcome.case_ids),
        "cases; seconds:",
        durations,
        "; zero provider calls",
        flush=True,
    )


def receipts_as_json(receipts):
    return [receipt.model_dump(mode="json") for receipt in receipts]


if __name__ == "__main__":
    main()
