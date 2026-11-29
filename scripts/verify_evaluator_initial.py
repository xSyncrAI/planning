"""064 real initial CSV/PDF development execution. No live SDK or private cohort."""

import json
import os
import subprocess
import sys
import tempfile
import traceback
from contextlib import nullcontext
from pathlib import Path

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.environment import Environment
from synthetic.evaluation.execution import execute_initial
from synthetic.evaluation.preparation import prepare
from synthetic.evaluation.private import PrivateStore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))


def run(*, probes=False, full=False, dataset="v0.1", actions=False, browser=False):
    previous = os.umask(0o077)
    try:
        with nullcontext(tempfile.mkdtemp(prefix="xs064-initial-")) as temp:
            base = Path(temp).resolve()
            cohort = base / "cohort"
            subprocess.run(
                [
                    str(ROOT / "synthetic/.venv/bin/python"),
                    "-m",
                    "synthetic.evaluation",
                    "build-development",
                    "--dataset",
                    dataset,
                    "--cohort-root",
                    str(cohort),
                ],
                check=True,
                capture_output=True,
            )
            store = PrivateStore(base / "run", create=True)
            environment = Environment(store, base / "runtime", cohort)
            try:
                manifest = environment.provision(
                    offline_pdf=True, workers=2 if full else 1
                )
                config = {
                    "dataset_version": dataset + "-development",
                    "cohort": "development",
                    "organization_id": manifest["organization_id"],
                    "versions": {
                        "software": "development",
                        "graph": "business-profiles-v1-v3",
                        "policy": "fixture-v0.1-zero-v1",
                        "parser": "pdf-regions-v1",
                        "prompt": "invoice-extraction-v1",
                    },
                    "providers": [
                        {
                            "stage": s,
                            "provider": "stub" if s == "extraction" else "none",
                            "model": "offline",
                            "input_tokens": 12000,
                            "output_tokens": 8192,
                            "max_attempts": 2,
                            "reserve_per_attempt_usd": "0",
                        }
                        for s in ("extraction", "matching", "explanation")
                    ],
                    "timeout_seconds": 650,
                    "spend_ceiling_usd": "0",
                    "repetitions": 1,
                    "scoring_version": "evaluation-064-v1",
                    "independence_attested": False,
                    "rehearsal_digest": None,
                }
                frozen = prepare(
                    store.root,
                    cohort,
                    config,
                    json.loads((cohort / "development.json").read_text()),
                )
                snapshot = execute_initial(
                    environment,
                    cohort,
                    frozen,
                    only_groups=None
                    if full
                    else {("DB3", "csv", 0), ("DB3", "pdf", 0)},
                )
                rows = [
                    r
                    for r in snapshot["executions"]
                    if r["plan"]["kind"] == "initial"
                    and (
                        full
                        or (
                            r["plan"]["batch_key"],
                            r["plan"]["path"],
                            r["plan"]["repetition"],
                        )
                        in {("DB3", "csv", 0), ("DB3", "pdf", 0)}
                    )
                ]
                failures = {
                    d.get("normalization", {}).get("reason")
                    for row in rows
                    for d in (row["observation"].get("intake") or {}).get(
                        "document_statuses", []
                    )
                    if d.get("normalization")
                    and d["normalization"].get("state") == "failed"
                }
                if failures:
                    print(
                        "064 development normalization_codes",
                        sorted(failures),
                        flush=True,
                    )
                counts = {}
                for row in rows:
                    key = row["plan"]["path"] + ":" + row["state"]
                    counts[key] = counts.get(key, 0) + 1
                # Development-only diagnostics disclose no source values or labels.
                print("064 terminal populations", counts, flush=True)
                for path in () if full else ("csv", "pdf"):
                    actual = [r for r in rows if r["plan"]["path"] == path]
                    assert actual and all(r["state"] == "completed" for r in actual), {
                        r["observation"].get("phase", "collect")
                        + ":"
                        + r["observation"].get("reason", "unknown")
                        for r in actual
                        if r["state"] != "completed"
                    }
                if actions or full:
                    from synthetic.evaluation.execution import execute_replays

                    snapshot = execute_replays(
                        environment,
                        cohort,
                        frozen,
                        only_batches=None if full else {"DB3", "DB4"},
                    )
                    print("064 action observations recorded", flush=True)
                if probes or (full and frozen["plan"]["probes"]):
                    from synthetic.evaluation.probes import execute_probes

                    snapshot = execute_probes(environment, cohort, frozen)
                    receipts = store.read("probe-receipts.json")
                    print("064 probe outcomes", receipts, flush=True)
                    print(
                        "064 probe failure_codes",
                        {
                            r["plan"].get("probe_id"): r["observation"].get("reason")
                            for r in snapshot["executions"]
                            if r["plan"].get("kind") == "probe"
                        },
                        flush=True,
                    )
                    assert all(r["isolation_pass"] for r in receipts.values())
                    explanation = next(
                        r
                        for r in snapshot["executions"]
                        if r["plan"].get("probe_id") == "explanation"
                    )
                    assert (
                        explanation["state"] == "completed"
                        and explanation["observation"]["isolation_pass"]
                    )
                if full:
                    from synthetic.evaluation.assessment import score_run
                    from synthetic.evaluation.execution import owner_client
                    from synthetic.evaluation.publication import (
                        export_report,
                        publish_and_readback,
                    )

                    scores = score_run(store, cohort, frozen)
                    store.put("scores.json", scores)
                    report = export_report(frozen, scores)
                    assert report == export_report(
                        frozen, score_run(store, cohort, frozen)
                    )
                    store.put("aggregate.json", report)
                    client = owner_client(environment)
                    try:
                        profile = environment.runtime / ".env.database-evaluation.json"
                        status = publish_and_readback(report, profile, client)
                        retry = publish_and_readback(report, profile, client)
                        assert status == "published" and retry == "already_published"
                        if browser:
                            verify_browser(environment, report, client)
                    finally:
                        client.close()
                    print(
                        "064 full accounting, stable aggregate and publication readback passed",
                        flush=True,
                    )
                before = snapshot
                after = execute_initial(
                    environment,
                    cohort,
                    frozen,
                    only_groups=None
                    if full
                    else {("DB3", "csv", 0), ("DB3", "pdf", 0)},
                )
                assert before == after
                print(
                    "PASS 064 real initial CSV/PDF, accepted identity mapping, full observations and no redispatch on resume"
                )
            except Exception as exc:
                store.write(
                    "verification-failure.json",
                    {
                        "type": type(exc).__name__,
                        "detail": str(exc),
                        "traceback": traceback.format_exc(),
                    },
                )
                print("064 failure_type", type(exc).__name__, flush=True)
                if isinstance(exc, EvaluationError):
                    print("064 refusal_code", str(exc), flush=True)
                if type(exc) is AssertionError:
                    print("064 development failure_codes", str(exc), flush=True)
                raise
            finally:
                environment.cleanup()
    finally:
        os.umask(previous)


def verify_browser(environment, report, client):
    import time

    import httpx

    node = "/opt/homebrew/opt/node@24/bin/node"
    folder = environment.runtime / "browser"
    folder.mkdir(mode=0o700)
    fixture = folder / "fixture.json"
    fixture.write_text(
        json.dumps(
            {
                "origin": environment.project.origin,
                "org": report["organization_id"],
                "run": report["run_id"],
                "secret": client.client.cookies.get("xs_owner_local"),
                "report": report,
                "evidence": str(folder / "evidence"),
            }
        )
    )
    log = (folder / "frontend.log").open("w")
    process = subprocess.Popen(
        [
            node,
            "node_modules/vite/bin/vite.js",
            "preview",
            "--host",
            "127.0.0.1",
            "--port",
            str(environment.project.ports["UI"]),
            "--strictPort",
        ],
        cwd=ROOT / "frontend",
        env={
            **os.environ,
            "SYNCRAI_DEV_API_TARGET": environment.store.read("environment.json")["api"],
        },
        stdout=log,
        stderr=log,
    )
    try:
        deadline = time.monotonic() + 30
        while True:
            try:
                if httpx.get(environment.project.origin, timeout=1).status_code == 200:
                    break
            except httpx.HTTPError:
                pass
            if time.monotonic() >= deadline:
                raise EvaluationError("frontend_readiness_timeout")
            time.sleep(0.2)
        result = subprocess.run(
            [node, "acceptance/evaluator-report.mjs"],
            check=False,
            cwd=ROOT / "frontend",
            env={**os.environ, "XS_EVALUATION_FIXTURE": str(fixture)},
            capture_output=True,
            text=True,
            timeout=120,
        )
        environment.store.put(
            "browser-verification.json",
            {
                "returncode": result.returncode,
                "stdout": result.stdout,
                "stderr": result.stderr,
            },
        )
        if result.returncode:
            raise EvaluationError("browser_verification_failed")
        print(result.stdout.strip(), flush=True)
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        log.close()


if __name__ == "__main__":
    try:
        import argparse

        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("--probes", action="store_true")
        parser.add_argument("--actions", action="store_true")
        parser.add_argument("--full", action="store_true")
        parser.add_argument("--browser", action="store_true")
        parser.add_argument("--dataset", choices=("v0.1", "v0.2"), default="v0.1")
        args = parser.parse_args()
        run(
            probes=args.probes,
            actions=args.actions,
            full=args.full,
            dataset=args.dataset,
            browser=args.browser,
        )
    except Exception:  # noqa: BLE001 - no source/SQL/credential exceptions on console
        raise SystemExit("FAIL 064 initial verification") from None
