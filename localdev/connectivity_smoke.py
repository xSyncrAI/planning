"""Bounded disposable three-service browser acceptance. No external targets."""

import argparse
import json
import os
import platform
import selectors
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import urllib.request
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def environment():
    return {
        k: v
        for k, v in os.environ.items()
        if not k.startswith(
            ("SYNCRAI_", "COMPOSE_", "XS_", "PG", "PLAYWRIGHT_", "NODE_OPTIONS")
        )
    }


def terminate(process):
    if process.poll() is None:
        os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=3)


class Failure(Exception):
    """Safe stage-specific error, never a raw subprocess/driver exception."""


class Harness:
    def __init__(self):
        self.project = "xsyncrai-smoke-" + uuid.uuid4().hex[:16]
        from localdev.owner_acceptance.resources import register

        register("compose", self.project)
        self.private = Path(tempfile.mkdtemp(prefix=self.project + "-"))
        self.env = environment()
        self.env.update(SYNCRAI_CONFIG_DIR=str(self.private))
        for key in ("UI", "API", "WORKFLOW", "DB", "MAIL"):
            self.env[f"SYNCRAI_{key}_PORT"] = "0"
        self.override = self.private / "smoke.json"
        self.override.write_text(
            json.dumps(
                {
                    "services": {
                        "api": {
                            "environment": {
                                "SYNCRAI_VALIDATION_ENABLED": "false",
                                "SYNCRAI_NORMALIZATION_ENABLED": "false",
                            }
                        }
                    }
                }
            )
        )
        self.log = (self.private / "commands.log").open("w+")
        self.children = []
        self.stage = "prepare"
        self.results = []
        self.created = False
        self.origin = None

    def command(self, args, timeout=180, expected=0, capture=False):
        process = subprocess.Popen(
            args,
            cwd=ROOT,
            env=self.env,
            start_new_session=True,
            stdout=subprocess.PIPE if capture else self.log,
            stderr=self.log,
            text=True,
        )
        self.children.append(process)
        from localdev.owner_acceptance.resources import register

        register("process", str(process.pid))
        try:
            output, _ = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            raise Failure("deadline exceeded") from None
        finally:
            terminate(process)
            from localdev.owner_acceptance.resources import unregister

            unregister("process", str(process.pid))
        if process.returncode != expected:
            raise Failure("command failed; inspect the documented stage")
        return output or ""

    def compose(self, *args, **kwargs):
        return self.command(
            [
                "docker",
                "compose",
                "--project-name",
                self.project,
                "--env-file",
                "/dev/null",
                "-f",
                str(ROOT / "compose.yaml"),
                "-f",
                str(self.override),
                "--profile",
                "tools",
                *args,
            ],
            **kwargs,
        )

    def admin(self, operation, expected="ok", code=0):
        output = self.compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--entrypoint",
            "python",
            "admin",
            "-m",
            "localdev.connectivity_admin",
            operation,
            expected=code,
            capture=True,
        )
        try:
            value = json.loads(output.strip().splitlines()[-1])
        except (ValueError, IndexError):
            raise Failure("invalid admin result") from None
        if value.get("result") != expected:
            raise Failure("unexpected admin result")
        details = value.get("details", {})
        if operation == "heads" and expected == "ok":
            self.observed_heads = details
        return details

    def passed(self, name, **details):
        self.results.append(dict(stage=name, status="passed", **details))
        print("PASS " + name, flush=True)

    def mapping(self, service, port):
        value = self.compose("port", service, str(port), capture=True).strip()
        host, port = value.rsplit(":", 1)
        if host != "127.0.0.1" or not port.isdigit():
            raise Failure("non-loopback mapping")
        return "http://" + value

    def live(self):
        with urllib.request.urlopen(self.api + "/health/live", timeout=10) as response:
            if response.status != 200:
                raise Failure("liveness failed")

    def browser(self, phase):
        process = subprocess.Popen(
            ["node", "acceptance/connectivity-smoke.mjs", self.origin, phase],
            cwd=ROOT / "frontend",
            env=self.env,
            start_new_session=True,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.log,
            text=True,
            bufsize=1,
        )
        self.children.append(process)
        deadline = time.monotonic() + 90
        events = []
        with selectors.DefaultSelector() as selector:
            selector.register(process.stdout, selectors.EVENT_READ)
            try:
                while True:
                    if not selector.select(max(0, deadline - time.monotonic())):
                        raise Failure("browser deadline exceeded")
                    line = process.stdout.readline()
                    if not line:
                        raise Failure("browser exited before completion")
                    try:
                        value = json.loads(line)
                    except ValueError:
                        raise Failure("invalid browser protocol") from None
                    event = value.get("event")
                    if event in ("stop", "restore"):
                        if (
                            phase not in ("api", "workflow")
                            or value.get("service") != phase
                        ):
                            raise Failure("invalid service control")
                        if events != ([] if event == "stop" else ["stop"]):
                            raise Failure("invalid control order")
                        events.append(event)
                        if event == "stop":
                            self.compose("stop", "--timeout", "5", phase, timeout=30)
                            if phase == "workflow":
                                self.live()
                            action = "stopped"
                        else:
                            self.compose(
                                "up",
                                "-d",
                                "--no-deps",
                                "--wait",
                                "--wait-timeout",
                                "30",
                                phase,
                                timeout=45,
                            )
                            if phase == "api":
                                self.api = self.mapping("api", 8000)
                            action = "restored"
                        process.stdin.write(json.dumps(dict(action=action)) + "\n")
                        process.stdin.flush()
                    elif event == "done":
                        if events != (
                            ["stop", "restore"] if phase in ("api", "workflow") else []
                        ):
                            raise Failure("missing outage evidence")
                        ids = value.get("ids", [])
                        if len(ids) != (3 if events else 1) or len(set(ids)) != len(
                            ids
                        ):
                            raise Failure("missing correlation evidence")
                        if (
                            process.wait(timeout=max(1, deadline - time.monotonic()))
                            != 0
                        ):
                            raise Failure("browser shutdown failed")
                        self.passed("browser " + phase, request_ids=ids)
                        return
                    else:
                        raise Failure(
                            "browser assertion failed at "
                            + str(value.get("stage", "protocol"))
                        )
            finally:
                terminate(process)
                process.stdin.close()
                process.stdout.close()

    def execute(self, fault):
        self.stage = "build"
        print("Building isolated smoke images", flush=True)
        self.compose("build", "frontend", "api", "workflow", "admin", timeout=900)
        self.created = True  # includes partial prepare containers/networks
        self.stage = "prepare"
        self.compose("run", "--rm", "--no-deps", "admin", "prepare", "--verification")
        config = json.loads(self.compose("config", "--format", "json", capture=True))
        for key in ("SYNCRAI_VALIDATION_ENABLED", "SYNCRAI_NORMALIZATION_ENABLED"):
            if config["services"]["api"]["environment"][key] != "false":
                raise Failure("consumer override missing")
        self.compose("up", "-d", "--wait", "--wait-timeout", "120", "postgres")
        if fault == "startup":
            raise Failure("injected startup failure")
        if fault == "interrupt":
            os.kill(os.getpid(), signal.SIGINT)
        self.stage = "migration negative gate"
        self.admin("partial")
        self.admin("heads", "migration_mismatch", 3)
        self.passed(self.stage)
        self.stage = "migrations and database"
        for _ in range(2):
            self.compose("run", "--rm", "--no-deps", "admin", "initialize")
        self.passed("migration heads", histories=self.admin("heads"))
        self.admin("database")
        self.passed("restricted database readiness")
        self.stage = "service startup"
        self.compose(
            "up",
            "-d",
            "--no-deps",
            "--wait",
            "--wait-timeout",
            "120",
            "frontend",
        )
        self.origin = self.mapping("frontend", 5173)
        override = json.loads(self.override.read_text())
        override["services"]["api"]["environment"].update(
            SYNCRAI_ACCOUNT_PUBLIC_ORIGIN=self.origin,
            SYNCRAI_ACCOUNT_TRUSTED_ORIGINS=json.dumps([self.origin]),
        )
        self.override.write_text(json.dumps(override))
        self.compose(
            "up",
            "-d",
            "--no-deps",
            "--wait",
            "--wait-timeout",
            "120",
            "api",
            "workflow",
        )
        self.api = self.mapping("api", 8000)
        for phase in ("success", "workflow", "api"):
            self.stage = "browser " + phase
            self.browser(phase)
        self.stage = "database outage"
        self.compose("stop", "--timeout", "5", "postgres", timeout=30)
        self.admin("database", "database_unavailable", 4)
        self.live()
        self.browser("database")
        self.compose(
            "up",
            "-d",
            "--no-deps",
            "--wait",
            "--wait-timeout",
            "60",
            "postgres",
            timeout=75,
        )
        self.admin("database")
        self.admin("heads")
        self.passed("database outage and recovery")

    def cleanup(self):
        for child in self.children:
            terminate(child)
        if self.created:
            self.compose(
                "down", "--volumes", "--remove-orphans", "--timeout", "5", timeout=120
            )
            for kind in ("container", "volume", "network"):
                remaining = self.command(
                    [
                        "docker",
                        kind,
                        "ls",
                        "-q",
                        "--filter",
                        "label=com.docker.compose.project=" + self.project,
                    ],
                    capture=True,
                    timeout=10,
                )
                if remaining.strip():
                    raise Failure("owned resources remain")
        self.log.close()
        shutil.rmtree(self.private)
        self.passed("owned cleanup")


def preflight():
    if sys.version_info[:2] != (3, 13):
        raise Failure("Python 3.13 required; see backend/README.md")
    env = environment()
    checks = [
        (["docker", "info"], ROOT),
        (["docker", "compose", "version"], ROOT),
        (
            [
                "node",
                "-e",
                'const [a,b]=process.versions.node.split(".").map(Number);'
                "process.exit(a===24&&b>=19?0:1)",
            ],
            ROOT,
        ),
        (
            ["node", "acceptance/connectivity-smoke.mjs", "--preflight"],
            ROOT / "frontend",
        ),
    ]
    for command, cwd in checks:
        try:
            subprocess.run(
                command,
                cwd=cwd,
                env=env,
                check=True,
                timeout=15,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.SubprocessError):
            raise Failure(
                "Prerequisites: Docker/Compose, Node 24, npm ci and "
                "npx playwright install chromium; see localdev/README.md"
            ) from None


def interrupted(_signum, _frame):
    raise KeyboardInterrupt()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fault", choices=("startup", "interrupt"))
    args = parser.parse_args()
    harness = None
    result = 1
    try:
        preflight()
        signal.signal(signal.SIGINT, interrupted)
        signal.signal(signal.SIGTERM, interrupted)
        harness = Harness()
        print("Smoke project: " + harness.project, flush=True)
        harness.execute(args.fault)
        result = 0
    except KeyboardInterrupt:
        print("FAIL interrupted", flush=True)
        if harness:
            harness.results.append(dict(stage=harness.stage, status="interrupted"))
        result = 130
    except Exception as exc:
        message = str(exc) if isinstance(exc, Failure) else type(exc).__name__
        print(
            "FAIL " + (harness.stage if harness else "prerequisites") + ": " + message,
            flush=True,
        )
        if harness:
            harness.results.append(dict(stage=harness.stage, status="failed"))
    finally:
        if harness:
            signal.signal(signal.SIGINT, signal.SIG_IGN)
            signal.signal(signal.SIGTERM, signal.SIG_IGN)
            try:
                harness.cleanup()
            except Exception:
                result = 1
                print(
                    "FAIL cleanup; retained private context: " + str(harness.private),
                    flush=True,
                )
            from localdev.owner_acceptance.evidence import evidence_path

            output = evidence_path(ROOT / "output/connectivity-smoke")
            output.mkdir(parents=True, exist_ok=True)
            report = output / (harness.project + ".json")
            report.write_text(
                json.dumps(
                    dict(
                        project=harness.project,
                        platform=platform.platform(),
                        migration_heads=getattr(harness, "observed_heads", {}),
                        exit_code=result,
                        stages=harness.results,
                    ),
                    indent=2,
                )
                + "\n"
            )
            report.chmod(0o600)
            print("Summary: " + str(report.relative_to(ROOT)), flush=True)
    return result


if __name__ == "__main__":
    sys.exit(main())
