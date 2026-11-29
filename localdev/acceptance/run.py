"""Disposable owner acceptance environment; run with backend Python."""

import argparse
import contextlib
import json
import os
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from database.cluster import DisposableCluster
from database.manage import initialize

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def ready(url, processes):
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if any(p.poll() is not None for p in processes):
            raise RuntimeError("Service exited during readiness")
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return
        except OSError:
            pass
        time.sleep(0.15)
    raise RuntimeError("Readiness deadline exceeded")


def run(fault=None):
    cluster = DisposableCluster()
    mail = None
    processes = []
    stage = "prerequisites"
    env = {k: v for k, v in os.environ.items() if not k.startswith("SYNCRAI_")}
    env["PYTHONPATH"] = str(ROOT / "backend") + os.pathsep + str(ROOT)
    logs = tempfile.TemporaryFile()
    error = None
    try:
        stage = "build"
        subprocess.run(
            ["npm", "run", "build"],
            cwd=FRONTEND,
            env=env,
            stdout=logs,
            stderr=logs,
            check=True,
            timeout=120,
        )
        with tempfile.TemporaryDirectory(prefix="xs015-") as folder:
            folder = Path(folder)
            stage = "database"
            cluster.start()
            initialize(cluster.target, cluster.admin_url())
            for capability in ["auth", "app"]:
                p = folder / (capability + ".json")
                p.write_text(
                    json.dumps(
                        dict(
                            host=cluster.target.host,
                            port=cluster.target.port,
                            database=cluster.target.database,
                            capability=capability,
                            **cluster.target.credentials[capability],
                        )
                    )
                )
                p.chmod(0o600)
            control = folder / "control.json"
            control.write_text(
                json.dumps(
                    dict(
                        url=cluster.admin_url(),
                        token=cluster.token,
                        effects=str(folder / "effects"),
                    )
                )
            )
            control.chmod(0o600)
            stage = "mail"
            result = subprocess.run(
                [
                    "docker",
                    "run",
                    "-d",
                    "--label",
                    "org.xsyncrai.run=" + cluster.token,
                    "-p",
                    "127.0.0.1::1025",
                    "-p",
                    "127.0.0.1::8025",
                    "axllent/mailpit:v1.32.0@sha256:0790692be935ea4420d085694f7985b1f692ca6a8771ab0e0bd8ba75ac180498",
                ],
                check=True,
                capture_output=True,
                text=True,
            )
            mail = result.stdout.strip()
            from localdev.owner_acceptance.resources import register

            register("container", mail)
            info = json.loads(subprocess.check_output(["docker", "inspect", mail]))[0]
            smtp, web = [
                info["NetworkSettings"]["Ports"][str(p) + "/tcp"][0]["HostPort"]
                for p in [1025, 8025]
            ]
            api_port, ui_port = port(), port()
            origin = f"http://127.0.0.1:{ui_port}"
            runtime = dict(
                env,
                SYNCRAI_ENVIRONMENT="test",
                XS_ACCEPTANCE_EFFECTS=str(folder / "effects"),
                SYNCRAI_ACCOUNT_LOCAL_HTTP="true",
                SYNCRAI_ACCOUNT_PUBLIC_ORIGIN=origin,
                SYNCRAI_ACCOUNT_TRUSTED_ORIGINS=json.dumps([origin]),
                SYNCRAI_ACCOUNT_DATABASE_FILE=str(folder / "auth.json"),
                SYNCRAI_BUSINESS_DATABASE_FILE=str(folder / "app.json"),
                SYNCRAI_ACCOUNT_SMTP_HOST="127.0.0.1",
                SYNCRAI_ACCOUNT_SMTP_PORT=smtp,
            )
            commands = [
                (
                    [
                        sys.executable,
                        "-m",
                        "uvicorn",
                        "localdev.acceptance.app:factory",
                        "--factory",
                        "--host",
                        "127.0.0.1",
                        "--port",
                        str(api_port),
                        "--no-access-log",
                        "--no-proxy-headers",
                    ],
                    ROOT,
                    runtime,
                ),
                (
                    [
                        "npm",
                        "run",
                        "preview",
                        "--",
                        "--port",
                        str(ui_port),
                        "--strictPort",
                    ],
                    FRONTEND,
                    dict(env, SYNCRAI_DEV_API_TARGET=f"http://127.0.0.1:{api_port}"),
                ),
            ]
            stage = "services"
            for cmd, cwd, child_env in commands:
                processes.append(
                    subprocess.Popen(
                        cmd,
                        cwd=cwd,
                        env=child_env,
                        stdout=logs,
                        stderr=logs,
                        start_new_session=True,
                    )
                )
                from localdev.owner_acceptance.resources import register

                register("process", str(processes[-1].pid))
            if fault == "startup":
                raise RuntimeError("Injected readiness failure")
            if fault == "interrupt":
                raise KeyboardInterrupt()
            ready(f"http://127.0.0.1:{api_port}/health", processes)
            ready(origin, processes)
            ready(f"http://127.0.0.1:{web}/api/v1/messages", processes)
            stage = "browser acceptance"
            from localdev.owner_acceptance.evidence import evidence_path

            account_evidence = evidence_path(ROOT / "output/account-acceptance")
            test_env = dict(
                env,
                XS_ACCOUNT_EVIDENCE=str(account_evidence),
                XS_ACCEPTANCE_ORIGIN=origin,
                XS_ACCEPTANCE_MAIL=f"http://127.0.0.1:{web}",
                XS_ACCEPTANCE_CONTROL=str(control),
                XS_ACCEPTANCE_SECRETS=str(folder / "secrets.json"),
                PLAYWRIGHT_NO_COPY_PROMPT="1",
                XS_ACCEPTANCE_PYTHON=sys.executable,
                XS_ACCEPTANCE_RUN=cluster.token,
            )
            runner = subprocess.Popen(
                ["npm", "run", "acceptance"],
                cwd=FRONTEND,
                env=test_env,
                stdout=logs,
                stderr=logs,
                start_new_session=True,
            )
            processes.append(runner)
            register("process", str(runner.pid))
            code = runner.wait(timeout=240)
            logs.seek(0)
            output = logs.read().decode(errors="replace")
            secret_file = folder / "secrets.json"
            if not secret_file.exists():
                raise RuntimeError("Missing secret scan evidence")
            secrets = json.loads(secret_file.read_text())
            from localdev.owner_acceptance.evidence import evidence_path

            reports = account_evidence / "artifacts"
            report_text = "".join(
                p.read_text(errors="replace")
                for p in reports.rglob("*")
                if p.is_file() and p.suffix != ".png"
            )
            if any(secret and secret in output + report_text for secret in secrets):
                raise RuntimeError("Secret scan failed")
            print("PASS secret scan", flush=True)
            # Runner emits safe fixed stage/outcome lines only; never dump raw logs.
            for line in output.splitlines():
                if line.startswith(
                    ("PASS ", "STAGE ", "passed:", "failed:", "timedOut:")
                ):
                    print(line)
            if code:
                raise RuntimeError("Acceptance assertions failed")
            stage = "complete"
    except BaseException as exc:
        error = exc
    finally:
        for process in reversed(processes):
            if process.poll() is None:
                with contextlib.suppress(ProcessLookupError):
                    os.killpg(process.pid, signal.SIGTERM)
                try:
                    process.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    os.killpg(process.pid, signal.SIGKILL)
                    process.wait(timeout=5)
            from localdev.owner_acceptance.resources import unregister

            unregister("process", str(process.pid))
        try:
            if mail:
                info = json.loads(subprocess.check_output(["docker", "inspect", mail]))[
                    0
                ]
                if (
                    info["Id"] != mail
                    or info["Config"]["Labels"].get("org.xsyncrai.run") != cluster.token
                ):
                    raise RuntimeError("Mail ownership mismatch")
                subprocess.run(
                    ["docker", "rm", "-f", mail], check=True, capture_output=True
                )
            cluster.close()
            print("PASS owned resources cleaned", flush=True)
        except Exception as exc:
            error = exc
            stage = "cleanup"
        logs.close()
    if error:
        print(
            f"Acceptance failed at {stage} ({type(error).__name__}); "
            "secret-bearing diagnostics suppressed.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(130))
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--fault",
        choices=["startup", "interrupt"],
        help="Exercise owned-resource cleanup without running browser tests",
    )
    sys.exit(run(parser.parse_args().fault))
