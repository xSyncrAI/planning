"""Harness-owned baseline partitions preserve tenant identity and native intake bounds."""

import base64
import hashlib
import json
import subprocess
from datetime import UTC, datetime
from uuid import uuid4

from synthetic.evaluation import EvaluationError

SERVICES = ("api", "sync-worker", "workflow", "workflow-worker")


def docker(environment, *args, data=None):
    result = subprocess.run(["docker", *args], input=data, capture_output=True, timeout=180, check=False)
    if result.returncode:
        environment.store.write(
            "partition-error-" + uuid4().hex + ".json",
            dict(
                returncode=result.returncode,
                stderr=result.stderr.decode(errors="replace"),
            ),
        )
        raise EvaluationError("partition_operation_failed")
    return result.stdout


def database_container(environment):
    ids = environment.capture(environment.project.compose, "ps", "-q", "postgres").stdout.split()
    if len(ids) != 1:
        raise EvaluationError("unowned_partition_database")
    return ids[0]


def snapshot(environment):
    target = environment.project.profile()
    evidence = docker(
        environment,
        "exec",
        database_container(environment),
        "psql",
        "-U",
        "postgres",
        "-d",
        target["database"],
        "-At",
        "-c",
        "SELECT (SELECT count(*) FROM app.documents)+(SELECT count(*) FROM evaluation.labels)",
    ).strip()
    if evidence != b"0":
        raise EvaluationError("baseline_contains_evidence")
    raw = docker(
        environment, "exec", database_container(environment), "pg_dump", "-U", "postgres", "-Fc", target["database"]
    )
    value = dict(
        database=target["database"], sha256=hashlib.sha256(raw).hexdigest(), data=base64.b64encode(raw).decode()
    )
    environment.store.write("baseline-database.json", value)
    return value["sha256"]


def activate(environment, key):
    store = environment.store
    starts = sorted(store.root.glob("partition-start-*.json"))
    if starts:
        latest = starts[-1]
        record = store.read(latest.name)
        ready = latest.name.replace("start", "ready")
        if record["key"] == key and (store.root / ready).exists():
            environment.inspect_isolation()
            return
        if not (store.root / ready).exists():
            if record["key"] != key:
                raise EvaluationError("partition_recovery_required")
            ordinal = record["ordinal"]
        else:
            if any(store.read(p.name)["key"] == key for p in starts):
                raise EvaluationError("partition_no_longer_active")
            ordinal = record["ordinal"] + 1
    else:
        ordinal = 0
    name = f"partition-start-{ordinal:04}.json"
    if not (store.root / name).exists():
        store.write(name, dict(key=key, ordinal=ordinal, recorded_at=datetime.now(UTC).isoformat()))
    baseline = store.read("baseline-database.json")
    raw = base64.b64decode(baseline["data"], validate=True)
    manifest = store.read("environment.json")
    if hashlib.sha256(raw).hexdigest() != baseline["sha256"] or baseline["sha256"] != manifest["baseline_sha256"]:
        raise EvaluationError("partition_baseline_changed")
    environment.capture(environment.project.compose, "stop", "-t", "10", *SERVICES)
    environment.capture(environment.project.compose, "rm", "-f", *SERVICES)
    # Inspect names and labels; never remove a guessed or neighboring volume.
    names = (
        docker(
            environment,
            "volume",
            "ls",
            "--filter",
            "label=com.docker.compose.project=" + environment.project.name,
            "--format",
            "{{.Name}}",
        )
        .decode()
        .split()
    )
    for volume in names:
        facts = json.loads(docker(environment, "volume", "inspect", volume))[0]
        labels = facts.get("Labels") or {}
        if labels.get("com.docker.compose.project") != environment.project.name:
            raise EvaluationError("unowned_partition_volume")
        if labels.get("com.docker.compose.volume") in {"quarantine", "evidence"}:
            docker(environment, "volume", "rm", volume)
    docker(
        environment,
        "exec",
        "-i",
        database_container(environment),
        "pg_restore",
        "-U",
        "postgres",
        "--clean",
        "--if-exists",
        "--single-transaction",
        "--exit-on-error",
        "-d",
        baseline["database"],
        data=raw,
    )
    environment.capture(
        environment.project.compose,
        "up",
        "-d",
        "--wait",
        "--wait-timeout",
        "120",
        "--scale",
        "workflow-worker=" + str(manifest["workers"]),
        *SERVICES,
    )
    environment.inspect_isolation()
    environment.verify_label_denial()
    store.write(
        f"partition-ready-{ordinal:04}.json", dict(key=key, ordinal=ordinal, baseline_sha256=baseline["sha256"])
    )
