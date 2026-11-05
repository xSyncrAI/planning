#!/usr/bin/env python3
"""Disposable real-session fixture for manual 051 browser acceptance.

Run with backend/.venv/bin/python from the root. After READY, start frontend dev
on 5191 and preview on 5192 using the printed API target (Node 24). The separate
loopback fixture on 5193 forwards only real API-issued synthetic session cookies.
It never runs in application images. Stop with Ctrl+C to remove its own project.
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

import httpx
import psycopg

ROOT = Path(__file__).resolve().parents[1]


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run():
    project = "xs051-verify-" + uuid4().hex[:12]
    with tempfile.TemporaryDirectory(
        prefix="xs051-compose-", dir=Path("/tmp").resolve()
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
            origin = "http://127.0.0.1:" + env["SYNCRAI_UI_PORT"]
            prefix = origin + "/api/v1/"
            with httpx.Client(timeout=20) as client:
                secret_values = []
                address = "owner-" + uuid4().hex + "@example.test"
                password = "  synthetic original glacier 81 ☃  "
                secret_values.append(password)
                mail = "http://127.0.0.1:" + env["SYNCRAI_MAIL_PORT"]

                def bootstrap(c=client):
                    r = c.get(prefix + "auth/csrf", headers={"Origin": origin})
                    assert r.status_code == 200
                    secret_values.append(r.json()["csrf_token"])
                    return {"Origin": origin, "X-CSRF-Token": r.json()["csrf_token"]}

                def mail_token(kind):
                    import re

                    with httpx.Client(timeout=10) as inbox:
                        messages = inbox.get(mail + "/api/v1/messages").json()[
                            "messages"
                        ]
                        message = inbox.get(
                            mail + "/api/v1/message/" + messages[0]["ID"]
                        ).json()
                    token = re.search(
                        "/" + kind + r"#token=([A-Za-z0-9_-]{43})", message["Text"]
                    ).group(1)
                    assert origin + "/" + kind + "#token=" in message["Text"]
                    secret_values.append(token)
                    return token

                h = bootstrap()
                assert (
                    client.post(
                        prefix + "auth/register",
                        headers=h,
                        json={
                            "name": "Synthetic Owner",
                            "organization_name": "Synthetic Org",
                            "email": address,
                            "password": password,
                        },
                    ).status_code
                    == 202
                )
                assert (
                    client.post(
                        prefix + "auth/verification/request",
                        headers=h,
                        json={"email": address},
                    ).status_code
                    == 202
                )
                verify = mail_token("verify-email")
                assert (
                    client.post(
                        prefix + "auth/verification/confirm",
                        headers=h,
                        json={"token": verify},
                    ).status_code
                    == 200
                )
                # Only this harness-owned listener forwards cookies issued by the real API.
                # It is never part of the application or production proxy.
                from http.server import BaseHTTPRequestHandler, HTTPServer
                class Bridge(BaseHTTPRequestHandler):
                    def log_message(self, *args): pass
                    def do_GET(self):
                        if self.path == "/":
                            self.send_response(200); self.send_header("Content-Type", "text/html"); self.end_headers()
                            self.wfile.write(b'<h1>Disposable 051 browser fixture</h1><form method="post" action="/session"><button>Start real synthetic session</button></form>')
                        else:
                            self.send_response(404); self.end_headers()
                    def do_POST(self):
                        with httpx.Client(timeout=20) as browser_client:
                            h = bootstrap(browser_client)
                            r = browser_client.post(prefix + "auth/login", headers=h, json={"email": address, "password": password})
                            assert r.status_code == 200
                            self.send_response(303)
                            for cookie in r.headers.get_list("set-cookie"):
                                self.send_header("Set-Cookie", cookie)
                            self.send_header("Location", "http://127.0.0.1:5191/overview")
                            self.end_headers()
                bridge = HTTPServer(("127.0.0.1", 5193), Bridge)
                Path("/tmp/xs051-ports.json").write_text(json.dumps({"origin": origin, "api": int(env["SYNCRAI_API_PORT"]), "workflow": int(env["SYNCRAI_WORKFLOW_PORT"]), "project": project}))
                print("READY 051 fixture bridge http://127.0.0.1:5193; SYNCRAI_DEV_API_TARGET=http://127.0.0.1:" + env["SYNCRAI_API_PORT"], flush=True)
                try:
                    bridge.serve_forever()
                except KeyboardInterrupt:
                    pass
                finally:
                    bridge.server_close()
        finally:
            compose("down", "--volumes", "--remove-orphans")
            print("Removed only harness-created Compose project " + project)


if __name__ == "__main__":
    run()
