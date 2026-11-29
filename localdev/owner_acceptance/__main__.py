"""Run current owner acceptance with isolated service targets and honest results."""

import argparse
import hashlib
import json
import os
import platform
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from scripts.owner_acceptance_stages import COMMANDS, TIMEOUTS

from localdev.owner_acceptance.evidence import (
    ROOT,
    atomic_json,
    deployment_metadata,
    frontend_build_identity,
    identity,
    require_frontend_build,
    same_source,
)
from localdev.owner_acceptance.manifest import STAGES, load
from localdev.owner_acceptance.resources import (
    cleanup_private_files,
    cleanup_registry,
    register,
    remove_cluster,
    unregister,
)
from localdev.owner_acceptance.runtime import (
    node_executable,
    offline_environment,
    preflight,
)


class Interrupted(Exception):
    """User interruption is a failed acceptance run, even after cleanup."""


def interrupted(_signum, _frame):
    raise Interrupted()


def stop(process):
    # The group may outlive an exited leader (for example npm's node child).
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    try:
        process.wait(timeout=30)
    except subprocess.TimeoutExpired:
        os.killpg(process.pid, signal.SIGKILL)
        process.wait(timeout=10)
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        return
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        try:
            os.killpg(process.pid, 0)
        except ProcessLookupError:
            return
        time.sleep(0.1)
    raise RuntimeError("Owned subprocess descendants remain")


def child(argv, env, timeout, folder):
    # Logs may contain private test fixtures or HTTP assertion details. Keep them
    # temporary and report only the bounded exception class/return code.
    with tempfile.TemporaryFile() as log:
        process = subprocess.Popen(
            argv, cwd=ROOT, env=env, stdout=log, stderr=log, start_new_session=True
        )
        try:
            register("process", str(process.pid))
            deadline = time.monotonic() + timeout
            next_update = time.monotonic() + 30
            while process.poll() is None:
                if time.monotonic() >= deadline:
                    raise TimeoutError("Acceptance child deadline exceeded")
                if time.monotonic() >= next_update:
                    print("RUNNING " + folder.name, flush=True)
                    next_update += 30
                time.sleep(0.2)
            if process.returncode:
                log.seek(0)
                content = log.read().decode(errors="replace")
                locations = [
                    {"file": Path(name).name, "line": int(line)}
                    for name, line in re.findall(
                        r'File "([^"\n]+)", line ([0-9]+)', content
                    )
                ]
                locations += [
                    {"file": Path(name).name, "line": int(line)}
                    for name, line in re.findall(
                        r"(?:file://)?([^\s()]+\.mjs):([0-9]+):[0-9]+", content
                    )
                ]
                atomic_json(
                    folder / "failure.json",
                    {
                        "returncode": process.returncode,
                        "locations": locations[-12:],
                    },
                )
                raise ChildProcessError("Acceptance child failed")
        finally:
            stop(process)
            unregister("process", str(process.pid))


def validate_report(data):
    from jsonschema import Draft202012Validator

    schema = json.loads(Path(__file__).with_name("report.schema.json").read_text())
    Draft202012Validator(schema).validate(data)
    if data["version"] != "owner-acceptance-v1" or set(data["stages"]) != set(STAGES):
        raise ValueError("Invalid acceptance report")
    allowed = {"pending", "running", "passed", "failed", "not-run"}
    if any(value["status"] not in allowed for value in data["stages"].values()):
        raise ValueError("Invalid stage result")
    if data["status"] == "passed" and (
        data["mode"] != "full"
        or data["cleanup"] != "passed"
        or not same_source(data["source_before"], data["source_after"])
        or any(v["status"] != "passed" for v in data["stages"].values())
        or data["paid_calls"] != 0
        or data.get("sentinel") != "preserved"
        or data.get("temporary_credentials") != "removed"
        or not data["resources"]
        or any(row["status"] != "passed" for row in data["resources"])
        or set(data["assertions"]) != set(load()["assertions"])
        or any(v["status"] != "passed" for v in data["assertions"].values())
    ):
        raise ValueError("Incomplete run cannot pass")


def run(stage=None, fault=None):
    manifest = load()
    run_id = "xs069-" + uuid4().hex
    folder = ROOT / "output/owner-acceptance" / run_id
    folder.mkdir(parents=True, mode=0o700)
    registry = folder / "private-registry"
    registry.mkdir(mode=0o700)
    before = identity()
    data = {
        "version": "owner-acceptance-v1",
        "run_id": run_id,
        "mode": "diagnostic" if stage or fault else "full",
        "started_at": datetime.now(timezone.utc).isoformat(),
        "platform": platform.system() + "/" + platform.machine(),
        "status": "running",
        "source_before": before,
        "source_after": None,
        "paid_calls": 0,
        "provider_mode": "offline",
        "mock_sha256": hashlib.sha256(
            (ROOT / "mocks/index.html").read_bytes()
        ).hexdigest(),
        "cleanup": "pending",
        "resources": [],
        "stages": {
            key: {
                "status": "pending" if not fault and stage in (None, key) else "not-run"
            }
            for key in STAGES
        },
        "assertions": {
            key: {"status": "pending", **value}
            for key, value in manifest["assertions"].items()
        },
        "limitations": [
            "Synthetic offline providers; no held-out or live-model reliability claim.",
            "064 independent; unfinished client journey and full-MVP 065 excluded.",
        ],
    }
    atomic_json(folder / "coverage.json", manifest)
    old_registry = os.environ.get("XS_ACCEPTANCE_REGISTRY")
    os.environ["XS_ACCEPTANCE_REGISTRY"] = str(registry)
    sentinel = None
    private_base = None
    phase = "prerequisites"
    try:
        data["tools"] = preflight()
        env = offline_environment()
        env.update(
            XS_ACCEPTANCE_RUN=run_id,
            XS_ACCEPTANCE_REGISTRY=str(registry),
            VITEST_MAX_WORKERS="2",
        )
        env["PATH"] = (
            str(Path(node_executable()).parent) + os.pathsep + env.get("PATH", "")
        )
        phase = "frontend_build"
        child(
            ["npm", "run", "build", "--prefix", "frontend"],
            env,
            240,
            folder,
        )
        data["frontend_dist_sha256"] = frontend_build_identity()
        # Use a neighboring labeled container as a sentinel; it is not registered
        # as child-owned and must survive all stage cleanup before owner removal.
        from database.cluster import DisposableCluster

        # Short paths also keep Chromium's Unix-domain socket names valid on macOS.
        private_base = Path(tempfile.mkdtemp(prefix="x69-", dir="/tmp"))
        atomic_json(folder / "private-workspace.json", {"path": str(private_base)})
        sentinel = DisposableCluster()
        atomic_json(folder / "sentinel.json", {"ownership_token": sentinel.token})
        os.environ.pop("XS_ACCEPTANCE_REGISTRY")
        try:
            sentinel.start()
        finally:
            os.environ["XS_ACCEPTANCE_REGISTRY"] = str(registry)
        with sentinel.admin() as c:
            c.execute("CREATE TABLE public.acceptance_sentinel(value text)")
            c.execute("INSERT INTO public.acceptance_sentinel VALUES('retained')")
        if fault:
            # Minimal real ownership control, separate from business acceptance.
            # Registered before injection; fallback must remove it and preserve
            # the independently owned neighboring sentinel.
            DisposableCluster().start()
            data["fault_control"] = fault
            if fault == "startup":
                raise RuntimeError("Injected startup failure")
            if fault == "interrupt":
                raise Interrupted()
        for key in () if fault else STAGES[:-1]:
            if stage and stage != key:
                continue
            require_frontend_build(data["frontend_dist_sha256"])
            started = time.monotonic()
            data["stages"][key] = {"status": "running"}
            atomic_json(folder / "report.json", data)
            phase = key
            print("STAGE " + key, flush=True)
            output = folder / key
            output.mkdir(mode=0o700)
            private_tmp = private_base / key / "private-tmp"
            private_tmp.mkdir(parents=True, mode=0o700)
            stage_env = dict(
                env, XS_ACCEPTANCE_EVIDENCE=str(output), TMPDIR=str(private_tmp)
            )
            deadline = time.monotonic() + TIMEOUTS[key]
            for command_number, argv in enumerate(COMMANDS[key], start=1):
                atomic_json(output / "command.json", {"number": command_number})
                command_env = dict(stage_env)
                if argv[0] == str(ROOT / "agentic-workflow/.venv/bin/python"):
                    command_env["PYTHONPATH"] = (
                        str(ROOT) + os.pathsep + str(ROOT / "agentic-workflow")
                    )
                child(argv, command_env, max(0, deadline - time.monotonic()), output)
            data["stages"][key] = {
                "status": "passed",
                "seconds": round(time.monotonic() - started, 3),
            }
            for value in data["assertions"].values():
                if value["stage"] == key:
                    value["status"] = "passed"
            print("PASS " + key, flush=True)
        phase = "source_identity"
        require_frontend_build(data["frontend_dist_sha256"])
        data["source_after"] = identity()
        if not same_source(before, data["source_after"]):
            raise RuntimeError("Source changed during acceptance")
    except (Exception, KeyboardInterrupt) as error:
        data["failure_type"] = type(error).__name__
        data["failure_phase"] = phase
        for value in data["stages"].values():
            if value["status"] == "running":
                value["status"] = "failed"
        data["status"] = "failed"
    finally:
        # A second interrupt cannot bypass owned-resource cleanup/reporting.
        handlers = {}
        if threading.current_thread() is threading.main_thread():
            for name in (signal.SIGINT, signal.SIGTERM):
                handlers[name] = signal.signal(name, signal.SIG_IGN)
        results, clean = cleanup_registry(registry)
        data["resources"] = results
        data["temporary_credentials"] = cleanup_private_files(folder, private_base)
        clean = clean and data["temporary_credentials"] != "failed"
        try:
            if sentinel:
                try:
                    with sentinel.admin() as c:
                        if c.execute(
                            "SELECT value FROM public.acceptance_sentinel"
                        ).fetchone() != ("retained",):
                            raise RuntimeError("Neighbor sentinel changed")
                    data["sentinel"] = "preserved"
                finally:
                    if sentinel.container_id:
                        sentinel.close()
                    else:
                        remove_cluster(sentinel.token)
        except (Exception, KeyboardInterrupt):
            clean = False
            data["sentinel"] = "failed"
        if fault == "cleanup":
            clean = False
            data["failure_type"] = "InjectedCleanupFailure"
        data["cleanup"] = "passed" if clean else "failed"
        if not clean:
            data["status"] = "failed"
        if data["source_after"] is None:
            data["source_after"] = identity()
        if data["status"] != "failed":
            data["stages"]["A10"] = {"status": "passed"}
            data["assertions"]["A10.required"]["status"] = "passed"
            data["status"] = "incomplete" if stage or fault else "passed"
        data["deployments"] = deployment_metadata(folder)
        data["finished_at"] = datetime.now(timezone.utc).isoformat()
        validate_report(data)
        atomic_json(folder / "report.json", data)
        for name, handler in handlers.items():
            signal.signal(name, handler)
        if old_registry is None:
            os.environ.pop("XS_ACCEPTANCE_REGISTRY", None)
        else:
            os.environ["XS_ACCEPTANCE_REGISTRY"] = old_registry
    print(
        data["status"].upper() + " " + str((folder / "report.json").relative_to(ROOT)),
        flush=True,
    )
    return 0 if data["status"] in {"passed", "incomplete"} else 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--stage", choices=STAGES[:-1], help="Diagnostic only; never a full-gate pass"
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="Validate and show coverage without starting services",
    )
    parser.add_argument(
        "--fault",
        choices=("startup", "interrupt", "cleanup"),
        help="Minimal owned-resource failure control; intentionally exits nonzero",
    )
    args = parser.parse_args()
    if args.stage and args.fault:
        parser.error("Use either --stage or --fault")
    if args.list:
        data = load()
        print(
            json.dumps(
                {
                    "stages": list(STAGES),
                    "stories": len(data["stories"]),
                    "mode": "inventory-only",
                },
                indent=2,
            )
        )
        return 0
    for name in (signal.SIGINT, signal.SIGTERM):
        signal.signal(name, interrupted)
    return run(args.stage, args.fault)


if __name__ == "__main__":
    sys.exit(main())
