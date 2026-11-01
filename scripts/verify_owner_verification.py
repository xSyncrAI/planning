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
    project = "xs011-verify-" + uuid4().hex[:12]
    with tempfile.TemporaryDirectory(prefix="xs011-compose-") as temp:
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
            with httpx.Client(timeout=15) as client:
                r = client.get(prefix + "auth/csrf", headers={"Origin": origin})
                assert r.status_code == 200, "bootstrap through UI proxy"
                headers = {"Origin": origin, "X-CSRF-Token": r.json()["csrf_token"]}
                payload = {
                    "name": "Synthetic Owner",
                    "organization_name": "Synthetic Org",
                    "email": "Owner+" + uuid4().hex + "@Example.test",
                    "password": "synthetic glacier network 81",
                }

                def submit(email):
                    return client.post(
                        prefix + "auth/register",
                        headers=headers,
                        json={**payload, "email": email},
                    )

                assert submit(payload["email"]).status_code == 202
                address = payload["email"].lower()
                mail_origin = "http://127.0.0.1:" + env["SYNCRAI_MAIL_PORT"]

                def send(email=address):
                    r = client.post(
                        prefix + "auth/verification/request",
                        json={"email": email},
                        headers=headers,
                    )
                    assert r.status_code == 202 and r.json() == {
                        "status": "verification_requested"
                    }
                    assert "set-cookie" not in r.headers
                    return r

                def token_from_mail():
                    import re

                    with httpx.Client(timeout=10) as inbox:
                        messages = inbox.get(mail_origin + "/api/v1/messages").json()[
                            "messages"
                        ]
                        message = inbox.get(
                            mail_origin + "/api/v1/message/" + messages[0]["ID"]
                        ).json()
                    token = re.search(
                        r"/verify-email#token=([A-Za-z0-9_-]{43})", message["Text"]
                    ).group(1)
                    assert origin + "/verify-email#token=" in message["Text"]
                    return token

                def confirm(token, status):
                    r = client.post(
                        prefix + "auth/verification/confirm",
                        json={"token": token},
                        headers=headers,
                    )
                    assert r.status_code == status
                    assert "set-cookie" not in r.headers and token not in r.text

                def cooldown():
                    with admin() as c:
                        c.execute(
                            "UPDATE app.owner_send_events SET created_at=created_at-interval '61 seconds'"
                        )

                def pending():
                    with admin() as c:
                        assert (
                            c.execute(
                                "SELECT verified_at FROM app.users WHERE email_key=%s",
                                (address,),
                            ).fetchone()[0]
                            is None
                        )

                send()
                first = token_from_mail()
                send("  " + address.upper() + "  ")
                assert token_from_mail() == first
                # Persisted CSRF/token survive a real API container restart.
                compose("up", "-d", "--force-recreate", "--wait", "api")
                confirm("z" * 43, 400)
                confirm("bad", 400)
                pending()
                cooldown()
                send()
                second = token_from_mail()
                assert second != first
                confirm(first, 400)
                with admin() as c:
                    c.execute(
                        "UPDATE app.account_tokens SET created_at=now()-interval '2 days',expires_at=now()-interval '1 second' WHERE consumed_at IS NULL"
                    )
                confirm(second, 400)
                pending()
                cooldown()
                send()
                third = token_from_mail()
                with admin() as c:
                    c.execute(
                        "UPDATE app.account_tokens SET purpose='reset_password' WHERE consumed_at IS NULL"
                    )
                confirm(third, 400)
                pending()
                # A failed delivery remains neutral; later admitted resend recovers.
                compose("stop", "mailpit")
                cooldown()
                send()
                pending()
                compose("up", "-d", "--wait", "mailpit")
                cooldown()
                send()
                final = token_from_mail()
                confirm(final, 200)
                confirm(final, 400)
                with admin() as c:
                    uid = c.execute(
                        "SELECT id FROM app.users WHERE email_key=%s AND verified_at IS NOT NULL",
                        (address,),
                    ).fetchone()[0]
                    assert (
                        c.execute(
                            "SELECT count(*) FROM app.owner_sessions WHERE user_id=%s",
                            (uid,),
                        ).fetchone()[0]
                        == 0
                    )
                # Fifth send exhausts the shared proxy IP bucket; headers cannot evade it.
                r = client.post(
                    prefix + "auth/verification/request",
                    json={"email": "unknown@example.test"},
                    headers={**headers, "X-Forwarded-For": "198.51.100.9"},
                )
                assert r.status_code == 202
                with admin() as c:
                    assert (
                        c.execute(
                            "SELECT count(*) FROM app.owner_send_events"
                        ).fetchone()[0]
                        == 5
                    )
                logs = compose("logs", "--no-color", "api", "workflow")
                assert all(token not in logs for token in (first, second, third, final))
                diagnostic = {
                    "schema_version": "1.0",
                    "request_id": str(uuid4()),
                    "message": "Hello xSyncrAI",
                }
                assert (
                    client.post(prefix + "demo-runs", json=diagnostic).status_code
                    == 200
                )
                compose("stop", "postgres")
                assert submit(payload["email"]).status_code == 503
                assert (
                    client.post(
                        prefix + "auth/verification/request",
                        json={"email": address},
                        headers=headers,
                    ).status_code
                    == 503
                )
                assert (
                    client.post(
                        prefix + "auth/verification/confirm",
                        json={"token": final},
                        headers=headers,
                    ).status_code
                    == 503
                )
                assert (
                    client.get(
                        "http://127.0.0.1:" + env["SYNCRAI_API_PORT"] + "/health/live"
                    ).status_code
                    == 200
                )
                assert (
                    client.post(prefix + "demo-runs", json=diagnostic).status_code
                    == 200
                )
                compose("up", "-d", "--wait", "postgres")
                assert submit(payload["email"]).status_code == 202
                confirm(final, 400)
                with admin() as c:
                    assert (
                        c.execute(
                            "SELECT count(*) FROM app.owner_send_events"
                        ).fetchone()[0]
                        == 5
                    )
            data = json.loads(compose("ps", "--format", "json").splitlines()[0])
            assert data  # process inventory is intentionally not printed
            mounts = json.loads(
                subprocess.check_output(
                    ["docker", "inspect", compose("ps", "-q", "api").strip()], text=True
                )
            )
            mounted = mounts[0]["Mounts"]
            assert {m["Destination"] for m in mounted} == {
                "/data/quarantine",
                "/data/evidence",
                "/run/secrets/account_auth",
            }
            assert not next(
                m for m in mounted if m["Destination"] == "/run/secrets/account_auth"
            )["RW"]
            print(
                "PASS 011 Compose: real Mailpit, protected proxy HTTP, replacement/expiry/wrong-purpose/replay, SMTP recovery, persistent throttles, no owner session, secret-free logs and DB-independent diagnostics"
            )
        finally:
            compose("down", "--volumes", "--remove-orphans")
            print("Removed only harness-created Compose project " + project)


if __name__ == "__main__":
    run()
