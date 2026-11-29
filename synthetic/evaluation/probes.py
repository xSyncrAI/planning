"""Prespecified bounded fault probes; only operational inputs cross into the worker."""

import json
import subprocess

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.execution import execute_initial, initial_groups
from synthetic.evaluation.ledger import Ledger
from synthetic.evaluation.preparation import digest
from synthetic.evaluation.private import canonical


def workers(environment):
    ids = environment.capture(environment.project.compose, "ps", "-q", "workflow-worker").stdout.split()
    if not ids:
        raise EvaluationError("missing_runtime_workers")
    return ids


def worker(environment):
    return workers(environment)[0]


def set_fault(environment, mode=None):
    if mode not in {None, "transient", "exhausted"}:
        raise EvaluationError("invalid_probe_mode")
    code = "from pathlib import Path;p=Path('/tmp/evaluation-fault');" + (
        "p.unlink(missing_ok=True)" if mode is None else "p.write_text(" + repr(mode) + ")"
    )
    for container in workers(environment):
        subprocess.run(["docker", "exec", container, "python", "-c", code], check=True, capture_output=True, timeout=30)


def check_projection(observation):
    return sorted(
        (c["check_type"], c["scope"], c["result"], tuple(c["codes"]))
        for c in observation.get("wire_result", {}).get("checks", [])
    )


def execute_probes(environment, cohort, frozen):
    book = Ledger(environment.store, frozen)
    by_id = {p["id"]: p for p in frozen["plan"].get("probes", [])}
    if not by_id:
        raise EvaluationError("no_eligible_probe_population")
    for name in ("transient", "exhausted", "unaffected"):
        existing = next(r for r in book.snapshot()["executions"] if r["execution_id"] == by_id[name]["execution_id"])
        if existing["state"] != "pending":
            continue
        group_key = next(iter(initial_groups(frozen, ("probe",), name)))
        environment.partition(digest([frozen["run_id"], *group_key])[:32])
        set_fault(environment, "exhausted" if name == "unaffected" else name)
        try:
            execute_initial(environment, cohort, frozen, kinds=("probe",), replay_id=name)
        finally:
            set_fault(environment)
    snapshot = book.snapshot()
    rows = {r["plan"].get("probe_id"): r for r in snapshot["executions"] if r["plan"]["kind"] == "probe"}
    # Measurements are separate immutable probe receipts, not edits to raw observations.
    baseline = next(
        (
            r
            for r in snapshot["executions"]
            if r["plan"]["kind"] == "initial"
            and r["plan"]["case_key"] == rows["unaffected"]["plan"]["case_key"]
            and r["plan"]["path"] == "csv"
            and r["state"] == "completed"
        ),
        None,
    )
    receipts = {}
    for name in ("transient", "exhausted", "unaffected"):
        row = rows[name]
        observation = row["observation"] or {}
        records = observation.get("wire_result", {}).get("extractions", [])
        if name == "transient":
            passed = (
                row["state"] == "completed"
                and records
                and all(
                    len(r["calls"]) == 2 and [c["outcome"] for c in r["calls"]] == ["server", "completed"]
                    for r in records
                )
            )
        elif name == "exhausted":
            passed = (
                row["state"] == "extraction_failed"
                and records
                and all(len(r["calls"]) == 2 and all(c["outcome"] == "server" for c in r["calls"]) for r in records)
                and not observation.get("detail", {}).get("state", {}).get("can_close", False)
            )
        else:
            passed = bool(
                baseline
                and row["state"] == "completed"
                and check_projection(observation) == check_projection(baseline["observation"])
            )
        receipts[name] = dict(isolation_pass=bool(passed), state=row["state"])
    environment.store.put("probe-receipts.json", receipts)
    entry = by_id["explanation"]
    existing = next(r for r in book.snapshot()["executions"] if r["execution_id"] == entry["execution_id"])
    if existing["state"] == "pending":
        source = rows["unaffected"]["observation"] or {}
        reconciliation = source.get("stages", {}).get("reconciliation")
        if reconciliation is None:
            book.observe(entry["execution_id"], "abstained", dict(reason="reconciliation_unavailable"))
        else:
            command = (
                "import sys,runpy;sys.path.insert(0,'/app');"
                "runpy.run_path('/app/evaluation_explanation_probe.py',run_name='__main__')"
            )
            result = subprocess.run(
                ["docker", "exec", "-i", worker(environment), "python", "-I", "-c", command],
                input=canonical(reconciliation),
                check=True,
                capture_output=True,
                timeout=60,
            )
            measurement = json.loads(result.stdout)
            book.observe(entry["execution_id"], "completed", measurement)
    return book.snapshot()
