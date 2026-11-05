#!/usr/bin/env python3
"""Disposable Compose HTTP acceptance; no caller-selected project/database."""

import json
import os
import socket
import subprocess
import tempfile
from pathlib import Path
from uuid import uuid4

import httpx
import psycopg

ROOT = Path(__file__).resolve().parents[1]


def port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def run():
    project = "xs012-verify-" + uuid4().hex[:12]
    with tempfile.TemporaryDirectory(prefix="xs012-compose-") as temp:
        env = dict(
            os.environ,
            SYNCRAI_CONFIG_DIR=temp,
            SYNCRAI_UI_PORT=str(port()),
            SYNCRAI_API_PORT=str(port()),
            SYNCRAI_WORKFLOW_PORT=str(port()),
            SYNCRAI_DB_PORT=str(port()),
            SYNCRAI_MAIL_PORT=str(port()),
        )

        def compose(*args):
            print("Compose acceptance: " + args[0], flush=True)
            if args[0] == "run":
                args = ("run", "-T", *args[1:])
            r = subprocess.run(
                [
                    "docker",
                    "compose",
                    "-f",
                    str(ROOT / "compose.yaml"),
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
            compose("run", "--rm", "--no-deps", "admin", "prepare", "--verification")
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
            compose("run", "--rm", "--no-deps", "admin", "initialize")
            origin = "http://127.0.0.1:" + env["SYNCRAI_UI_PORT"]
            prefix = origin + "/api/v1/"
            with httpx.Client(timeout=20) as client:
                secrets_seen = []

                def bootstrap(c=client):
                    r = c.get(prefix + "auth/csrf", headers={"Origin": origin})
                    assert r.status_code == 200, "trusted bootstrap"
                    proof = r.json()["csrf_token"]
                    secrets_seen.append(proof)
                    return {"Origin": origin, "X-CSRF-Token": proof}

                def sign_in(c=client, password="  synthetic glacier network 81 ☃  "):
                    h = bootstrap(c)
                    r = c.post(
                        prefix + "auth/login",
                        headers=h,
                        json={"email": address.upper(), "password": password},
                    )
                    assert r.status_code == 200, ("login", r.status_code)
                    assert (
                        "HttpOnly" in r.headers["set-cookie"]
                        and "Domain" not in r.headers["set-cookie"]
                    )
                    proof = r.json()["csrf_token"]
                    secrets_seen.extend([proof, c.cookies.get("xs_owner_local")])
                    return {"Origin": origin, "X-CSRF-Token": proof}

                address = "owner-" + uuid4().hex + "@example.test"
                password = "  synthetic glacier network 81 ☃  "
                secrets_seen.append(password)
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
                # Real Mailpit verification; no runtime verification bypass.
                assert (
                    client.post(
                        prefix + "auth/verification/request",
                        headers=h,
                        json={"email": address},
                    ).status_code
                    == 202
                )
                with httpx.Client(timeout=10) as inbox:
                    mail = "http://127.0.0.1:" + env["SYNCRAI_MAIL_PORT"]
                    messages = inbox.get(mail + "/api/v1/messages").json()["messages"]
                    message = inbox.get(
                        mail + "/api/v1/message/" + messages[0]["ID"]
                    ).json()
                import re

                token = re.search(
                    r"/verify-email#token=([A-Za-z0-9_-]{43})", message["Text"]
                ).group(1)
                secrets_seen.append(token)
                assert (
                    client.post(
                        prefix + "auth/verification/confirm",
                        headers=h,
                        json={"token": token},
                    ).status_code
                    == 200
                )
                # Failures do not disclose account existence or establish a session.
                for email in (address, "unknown@example.test"):
                    r = client.post(
                        prefix + "auth/login",
                        headers=h,
                        json={
                            "email": email,
                            "password": "incorrect synthetic password",
                        },
                    )
                    assert r.status_code == 401 and "set-cookie" not in r.headers
                assert (
                    client.post(
                        prefix + "auth/login",
                        json={"email": address, "password": password},
                    ).status_code
                    == 403
                )
                with admin() as c:
                    c.execute("DELETE FROM app.owner_login_attempts")
                h = sign_in()
                context = client.get(prefix + "auth/me")
                assert context.status_code == 200
                assert len(context.json()["memberships"]) == 1
                expiry = context.json()["expires_at"]
                old = dict(h)
                h = bootstrap()
                assert (
                    client.post(prefix + "auth/logout", headers=old).status_code == 403
                )
                assert (
                    client.post(
                        prefix + "auth/logout",
                        headers={**h, "Origin": "https://evil.test"},
                    ).status_code
                    == 403
                )
                compose("up", "-d", "--force-recreate", "--wait", "api")
                assert client.get(prefix + "auth/me").json()["expires_at"] == expiry
                compose("restart", "postgres")
                compose("up", "-d", "--wait", "postgres")
                assert client.get(prefix + "auth/me").status_code == 200
                # Independent cookie jars establish independent sessions.
                with httpx.Client(timeout=20) as other:
                    other_h = sign_in(other)
                    assert (
                        client.post(prefix + "auth/logout", headers=h).status_code
                        == 200
                    )
                    assert client.get(prefix + "auth/me").status_code == 401
                    assert other.get(prefix + "auth/me").status_code == 200
                    assert (
                        other.post(prefix + "auth/logout", headers=other_h).status_code
                        == 200
                    )
                h = sign_in()
                # Admin-only fixture expiry and lifecycle changes; no exposed bypass API.
                with admin() as c:
                    c.execute(
                        "UPDATE app.owner_sessions SET created_at=now()-interval '9 hours',expires_at=now() WHERE revoked_at IS NULL"
                    )
                assert client.get(prefix + "auth/me").status_code == 401
                client.cookies.clear()
                h = sign_in()
                with admin() as c:
                    c.execute("UPDATE app.memberships SET revoked_at=now()")
                assert client.get(prefix + "auth/me").json()["memberships"] == []
                with admin() as c:
                    c.execute("UPDATE app.users SET credential_version=2")
                assert client.get(prefix + "auth/me").status_code == 401
                with admin() as c:
                    c.execute("UPDATE app.users SET credential_version=1")
                    c.execute("UPDATE app.memberships SET revoked_at=NULL")
                client.cookies.clear()
                h = bootstrap()
                for _ in range(10):
                    assert (
                        client.post(
                            prefix + "auth/login",
                            headers=h,
                            json={
                                "email": address,
                                "password": "incorrect synthetic password",
                            },
                        ).status_code
                        == 401
                    )
                r = client.post(
                    prefix + "auth/login",
                    headers={**h, "X-Forwarded-For": "198.51.100.99"},
                    json={"email": address, "password": password},
                )
                assert (
                    r.status_code == 429 and 1 <= int(r.headers["retry-after"]) <= 900
                )
                compose("up", "-d", "--force-recreate", "--wait", "api")
                assert (
                    client.post(
                        prefix + "auth/login",
                        headers=h,
                        json={"email": "other@example.test", "password": password},
                    ).status_code
                    == 429
                )
                with admin() as c:
                    c.execute(
                        "UPDATE app.owner_login_attempts SET admitted_at=now()-interval '15 minutes'"
                    )
                h = sign_in()
                compose("stop", "postgres")
                r = client.post(prefix + "auth/logout", headers=h)
                assert r.status_code == 503 and "set-cookie" not in r.headers
                assert client.get(prefix + "auth/me").status_code == 503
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
                assert client.post(prefix + "auth/logout", headers=h).status_code == 200
                logs = compose("logs", "--no-color", "api", "frontend", "workflow")
                assert all(value not in logs for value in secrets_seen)
                print(
                    "PASS 012 proxy cookies, Mailpit verification, login/logout/me, CSRF, API/DB restart, independent sessions, expiry/version/membership fences, durable throttles, spoof rejection, safe outage and secret-free logs",
                    flush=True,
                )
        finally:
            compose("down", "--volumes", "--remove-orphans")
            print("Removed only harness-created Compose project " + project)


if __name__ == "__main__":
    run()
