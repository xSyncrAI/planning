#!/usr/bin/env python3
"""Disposable Compose HTTP acceptance; no caller-selected project/database."""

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
    project = "xs014-verify-" + uuid4().hex[:12]
    with tempfile.TemporaryDirectory(
        prefix="xs014-compose-", dir=Path("/tmp").resolve()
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
            with httpx.Client(timeout=20) as client, httpx.Client(timeout=20) as other:
                secret_values = []
                address = "owner-" + uuid4().hex + "@example.test"
                password = "  synthetic original glacier 81 ☃  "
                new_password = "  synthetic recovery glacier 82 ☃  "
                secret_values.extend([password, new_password])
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

                def login(c=client, pwd=password, status=200):
                    h = bootstrap(c)
                    r = c.post(
                        prefix + "auth/login",
                        headers=h,
                        json={"email": address, "password": pwd},
                    )
                    assert r.status_code == status, ("login", r.status_code)
                    if status == 200:
                        secret_values.extend(
                            [r.json()["csrf_token"], c.cookies.get("xs_owner_local")]
                        )
                        return {
                            "Origin": origin,
                            "X-CSRF-Token": r.json()["csrf_token"],
                        }
                    return h

                def request(h, c=client, email=address):
                    r = c.post(
                        prefix + "auth/recovery/request",
                        headers=h,
                        json={"email": email},
                    )
                    assert r.status_code == 202 and r.json() == {
                        "status": "recovery_requested"
                    }
                    assert "set-cookie" not in r.headers

                def confirm(token, h, c=client, status=200, pwd=new_password):
                    r = c.post(
                        prefix + "auth/recovery/confirm",
                        headers=h,
                        json={"token": token, "password": pwd},
                    )
                    assert r.status_code == status, ("reset", r.status_code)
                    assert token not in r.text and pwd not in r.text
                    return r

                def clear_send():
                    with admin() as c:
                        c.execute("DELETE FROM app.recovery_send_events")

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
                h = login()
                login(other)
                # Request and replacement never revoke sessions; signed-in proof works.
                request(h)
                first = mail_token("reset-password")
                assert (
                    client.get(prefix + "auth/me").status_code == 200
                    and other.get(prefix + "auth/me").status_code == 200
                )
                request(h)
                assert mail_token("reset-password") == first
                clear_send()
                request(h)
                second = mail_token("reset-password")
                assert first != second
                confirm(first, h, status=400)
                # Password rejection cannot consume the link.
                confirm(second, h, status=422, pwd="short")
                assert (
                    client.post(
                        prefix + "auth/recovery/confirm",
                        json={"token": second, "password": new_password},
                    ).status_code
                    == 403
                )
                r = confirm(second, h)
                assert (
                    r.json() == {"status": "password_reset"}
                    and "Max-Age=0" in r.headers["set-cookie"]
                )
                assert client.get(prefix + "auth/me").status_code == 401
                assert other.get(prefix + "auth/me").status_code == 401
                login(pwd=password, status=401)
                h = bootstrap()
                confirm(second, h, status=400)
                h = login(pwd=new_password)
                # Restart keeps current session and recovery links intact.
                clear_send()
                request(h)
                third = mail_token("reset-password")
                compose("restart", "api")
                compose("up", "-d", "--wait", "api")
                compose("restart", "postgres")
                compose("up", "-d", "--wait", "postgres")
                assert client.get(prefix + "auth/me").status_code == 200
                with admin() as c:
                    c.execute(
                        "UPDATE app.account_tokens SET created_at=now()-interval '1 hour',expires_at=now() WHERE purpose='reset_password' AND consumed_at IS NULL"
                    )
                confirm(third, h, status=400)
                clear_send()
                request(h)
                wrong = mail_token("reset-password")
                with admin() as c:
                    c.execute(
                        "UPDATE app.account_tokens SET purpose='verify_email' WHERE purpose='reset_password' AND consumed_at IS NULL"
                    )
                confirm(wrong, h, status=400)
                # Delivery failure is generic and does not change credentials/sessions.
                compose("stop", "mailpit")
                clear_send()
                request(h)
                assert client.get(prefix + "auth/me").status_code == 200
                request(h, email="unknown@example.test")
                compose("up", "-d", "--wait", "mailpit")
                clear_send()
                request(h)
                final = mail_token("reset-password")
                # Sign out, then consume with a different pre-login browser context.
                assert client.post(prefix + "auth/logout", headers=h).status_code == 200
                h = bootstrap()
                confirm(final, h)
                h = login(pwd=new_password)
                assert client.post(prefix + "auth/logout", headers=h).status_code == 200
                h = bootstrap()
                with admin() as c:
                    c.execute("DELETE FROM app.recovery_attempts")
                for _ in range(10):
                    confirm("z" * 43, h, status=400)
                r = confirm(
                    "z" * 43, {**h, "X-Forwarded-For": "198.51.100.99"}, status=429
                )
                assert 1 <= int(r.headers["retry-after"]) <= 900
                compose("restart", "api")
                compose("up", "-d", "--wait", "api")
                confirm("y" * 43, h, status=429)
                with admin() as c:
                    c.execute(
                        "UPDATE app.recovery_attempts SET admitted_at=now()-interval '15 minutes'"
                    )
                confirm("z" * 43, h, status=400)
                # Unknown requests consume the same IP budget; restart does not reset it.
                clear_send()
                for i in range(5):
                    request(h, email=f"unknown{i}@example.test")
                request(h, email=address)
                with admin() as c:
                    assert (
                        c.execute(
                            "SELECT count(*) FROM app.recovery_send_events"
                        ).fetchone()[0]
                        == 5
                    )
                compose("restart", "api")
                compose("up", "-d", "--wait", "api")
                request(h, email=address)
                with admin() as c:
                    assert (
                        c.execute(
                            "SELECT count(*) FROM app.recovery_send_events"
                        ).fetchone()[0]
                        == 5
                    )
                compose("stop", "postgres")
                assert (
                    client.post(
                        prefix + "auth/recovery/request",
                        headers=h,
                        json={"email": address},
                    ).status_code
                    == 503
                )
                confirm(final, h, status=503)
                diagnostic = {
                    "schema_version": "1.0",
                    "request_id": str(uuid4()),
                    "message": "Hello xSyncrAI",
                }
                assert (
                    client.post(prefix + "demo-runs", json=diagnostic).status_code
                    == 200
                )
                assert (
                    client.get(
                        "http://127.0.0.1:" + env["SYNCRAI_API_PORT"] + "/health/live"
                    ).status_code
                    == 200
                )
                compose("up", "-d", "--wait", "postgres")
                assert (
                    client.get(
                        prefix + "auth/csrf", headers={"Origin": origin}
                    ).status_code
                    == 200
                )
                logs = compose("logs", "--no-color", "api", "frontend", "workflow")
                assert all(value not in logs for value in secret_values)
                print(
                    "PASS 014 real Mailpit/proxy reset, pre-login/owner CSRF, replacement/expiry/purpose/replay, all-session revocation, fresh login, SMTP/database recovery, restart-persistent limits, spoof rejection and secret-free logs",
                    flush=True,
                )
        finally:
            compose("down", "--volumes", "--remove-orphans")
            print("Removed only harness-created Compose project " + project)


if __name__ == "__main__":
    run()
