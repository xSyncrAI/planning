#!/usr/bin/env python3
"""Disposable Compose HTTP acceptance; no caller-selected project/database."""

import json
import os
import socket
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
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
    project = "xs010-verify-" + uuid4().hex[:12]
    with tempfile.TemporaryDirectory(prefix="xs010-compose-") as temp:
        env = dict(
            os.environ,
            SYNCRAI_CONFIG_DIR=temp,
            SYNCRAI_UI_PORT=str(port()),
            SYNCRAI_API_PORT=str(port()),
            SYNCRAI_WORKFLOW_PORT=str(port()),
            SYNCRAI_DB_PORT=str(port()),
        )

        def compose(*args):
            print("Compose acceptance: " + args[0], flush=True)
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
                capture_output=True,
                check=False,
            )
            if r.returncode:
                # Do not expose private profile contents or inspected environment.
                raise RuntimeError("Compose operation failed: " + args[0])
            return r.stdout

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
                accounts = [payload["email"].lower()]

                def submit(email):
                    return client.post(
                        prefix + "auth/register",
                        headers=headers,
                        json={**payload, "email": email},
                    )

                for email in (payload["email"], " " + payload["email"].upper() + " "):
                    r = submit(email)
                    assert r.status_code == 202 and r.json() == {
                        "status": "registration_received"
                    }
                    assert "set-cookie" not in r.headers
                compose("up", "-d", "--force-recreate", "--wait", "api")
                assert submit(payload["email"]).status_code == 202
                email = "Concurrent+" + uuid4().hex + "@Example.test"
                accounts.append(email.lower())
                with ThreadPoolExecutor(max_workers=4) as pool:
                    responses = list(
                        pool.map(
                            submit, [email, " " + email.upper() + " ", email, email]
                        )
                    )
                assert all(r.status_code in (202, 503) for r in responses)
                assert submit(email).status_code == 202
                with admin() as c:
                    for address in accounts:
                        row = c.execute(
                            "SELECT u.id,u.verified_at,c.password_hash FROM app.users u JOIN app.user_credentials c ON c.user_id=u.id WHERE u.email_key=%s",
                            (address,),
                        ).fetchall()
                        assert (
                            len(row) == 1
                            and row[0][1] is None
                            and row[0][2].startswith("$argon2id$")
                        )
                        uid = row[0][0]
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.memberships WHERE user_id=%s",
                                (uid,),
                            ).fetchone()[0]
                            == 1
                        )
                        for table in ("owner_sessions", "account_tokens"):
                            assert (
                                c.execute(
                                    f"SELECT count(*) FROM app.{table} WHERE user_id=%s",
                                    (uid,),
                                ).fetchone()[0]
                                == 0
                            )
                    c.execute(
                        "CREATE FUNCTION app.test_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected'; END $$"
                    )
                    c.execute(
                        "CREATE TRIGGER test_fail BEFORE INSERT ON app.memberships FOR EACH ROW EXECUTE FUNCTION app.test_fail()"
                    )
                rollback = "rollback-" + uuid4().hex + "@example.test"
                try:
                    r = submit(rollback)
                    assert r.status_code == 503 and "injected" not in r.text
                    with admin() as c:
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.users WHERE email_key=%s",
                                (rollback,),
                            ).fetchone()[0]
                            == 0
                        )
                finally:
                    with admin() as c:
                        c.execute("DROP TRIGGER test_fail ON app.memberships")
                        c.execute("DROP FUNCTION app.test_fail()")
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
                "PASS Compose: clean images, restricted read-only capability, proxy HTTP, two accounts, duplicate races, API/DB restart retention, rollback and DB-independent diagnostics"
            )
        finally:
            compose("down", "--volumes", "--remove-orphans")
            print("Removed only harness-created Compose project " + project)


if __name__ == "__main__":
    run()
