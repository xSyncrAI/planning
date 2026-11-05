#!/usr/bin/env python3
"""Disposable real-account environment for manual 052 browser acceptance.

Run with backend/.venv/bin/python from the root. After READY, use the printed
API target for dev 5191/preview 5192. Register and follow real Mailpit messages
through the actual account pages. Ctrl+C removes only this harness's project.
"""

import json
import os
import socket
import subprocess
import sys
import tempfile
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import psycopg

ROOT = Path(__file__).resolve().parents[1]


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run():
    project = "xs052-verify-" + uuid4().hex[:12]
    with tempfile.TemporaryDirectory(
        prefix="xs052-compose-", dir=Path("/tmp").resolve()
    ) as temp:
        env = dict(
            os.environ,
            SYNCRAI_CONFIG_DIR=temp,
            SYNCRAI_UI_PORT=str(port()),
            SYNCRAI_API_PORT=str(port()),
            SYNCRAI_WORKFLOW_PORT=str(port()),
            SYNCRAI_DB_PORT=str(port()),
            SYNCRAI_MAIL_PORT=str(port()),
        )

        compose_file = ROOT / "compose.yaml"

        def compose(*args):
            print("Compose acceptance: " + args[0], flush=True)
            if args[0] == "run":
                args = ("run", "-T", *args[1:])
            r = subprocess.run(
                [
                    "docker",
                    "compose",
                    "-f",
                    str(compose_file),
                    "-p",
                    project,
                    "--profile",
                    "tools",
                    *args,
                ],
                env=env,
                text=True,
                capture_output=args[0] != "run",
                check=False,
                timeout=300 if args[0] == "build" else 180,
            )
            if r.returncode:
                # Do not expose private profile contents or inspected environment.
                raise RuntimeError("Compose operation failed: " + args[0])
            return r.stdout or ""

        def admin():
            return psycopg.connect(
                host="127.0.0.1",
                port=int(env["SYNCRAI_DB_PORT"]),
                dbname="xsyncrai",
                user="postgres",
                password=Path(temp, "postgres-password").read_text().strip(),
                autocommit=True,
            )

        try:
            compose("build", "frontend", "workflow", "api", "admin")
            # Use the same administrative helpers on the host for harness-owned
            # preparation; Docker Desktop can stall creating a one-shot admin.
            sys.path.insert(0, str(ROOT))
            from psycopg.conninfo import make_conninfo

            from database.manage import initialize
            from database.settings import Target
            from localdev import manage as admin_tools

            with (
                patch.object(admin_tools, "PRIVATE", Path(temp)),
                patch.object(
                    admin_tools, "PROFILE", Path(temp) / ".env.database-compose.json"
                ),
            ):
                admin_tools.prepare(verification=True)
            # Keep the production Compose file unchanged. This disposable copy
            # avoids host secret bind mounts, which Docker Desktop can stall on.
            rendered = json.loads(compose("config", "--format", "json"))
            postgres = rendered["services"]["postgres"]
            postgres["secrets"] = []
            postgres["environment"].pop("POSTGRES_PASSWORD_FILE", None)
            postgres["environment"]["POSTGRES_PASSWORD"] = (
                Path(temp, "postgres-password").read_text().strip()
            )
            api = rendered["services"]["api"]
            api["secrets"] = []
            api["environment"]["SYNCRAI_ACCOUNT_DATABASE_FILE"] = (
                "/app/recovery-auth.json"
            )
            api["environment"]["SYNCRAI_ACCOUNT_PUBLIC_ORIGIN"] = "http://127.0.0.1:5191"
            api["environment"]["SYNCRAI_ACCOUNT_TRUSTED_ORIGINS"] = json.dumps(["http://127.0.0.1:5191", "http://127.0.0.1:5192", "http://127.0.0.1:" + env["SYNCRAI_UI_PORT"]])
            rendered["services"].pop("admin", None)
            rendered.pop("secrets", None)
            compose_file = Path(temp) / "compose-verification.json"
            compose_file.write_text(json.dumps(rendered))
            compose_file.chmod(0o600)
            compose(
                "up",
                "-d",
                "--wait",
                "--wait-timeout",
                "120",
                "postgres",
                "mailpit",
                "api",
                "frontend",
                "workflow",
            )
            # API identity is unchanged: only its restricted auth profile is
            # copied into the root-owned image filesystem (runtime cannot write it).
            api_id = compose("ps", "-q", "api").strip()
            subprocess.run(
                [
                    "docker",
                    "cp",
                    str(Path(temp) / "api-auth.json"),
                    api_id + ":/app/recovery-auth.json",
                ],
                check=True,
                capture_output=True,
            )
            private_target = Target.load(Path(temp) / ".env.database-compose.json")
            host_target = replace(
                private_target, host="127.0.0.1", port=int(env["SYNCRAI_DB_PORT"])
            )
            initialize(
                host_target,
                make_conninfo(
                    host=host_target.host,
                    port=host_target.port,
                    dbname=host_target.database,
                    user="postgres",
                    password=Path(temp, "postgres-password").read_text().strip(),
                ),
            )
            import signal
            ports = {"api": int(env["SYNCRAI_API_PORT"]), "workflow": int(env["SYNCRAI_WORKFLOW_PORT"]), "mail": int(env["SYNCRAI_MAIL_PORT"]), "project": project}
            Path("/tmp/xs052-ports.json").write_text(json.dumps(ports))
            print("READY disposable account environment " + json.dumps(ports), flush=True)
            print("Start Vite dev on 5191 and preview on 5192 with SYNCRAI_DEV_API_TARGET=http://127.0.0.1:" + env["SYNCRAI_API_PORT"], flush=True)
            print("Register through the actual account pages; no sample login or token-return endpoint is installed.", flush=True)
            try:
                signal.pause()
            except KeyboardInterrupt:
                pass
        finally:
            compose("down", "--volumes", "--remove-orphans")
            print("Removed only harness-created Compose project " + project)


if __name__ == "__main__":
    run()
