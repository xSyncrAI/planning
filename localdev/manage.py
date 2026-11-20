"""Explicit Compose administration and dependency checks. Never prints secrets."""

import argparse
import json
import os
import re
import secrets
import smtplib
import socket
import struct
import sys
import time
import urllib.request
import uuid
from email.message import EmailMessage
from pathlib import Path

import psycopg
from database.manage import HISTORIES, configuration, initialize, migrate
from database.settings import CAPABILITIES, Target
from psycopg.conninfo import make_conninfo

PRIVATE = Path("/private")
PROFILE = PRIVATE / ".env.database-compose.json"
DEMO_CLAIM = "demo-claim.json"
DEMO_OPERATIONS = (
    "demo-bootstrap",
    "demo-preflight",
    "demo-provision",
    "demo-accounts",
    "demo-status",
    "demo-reset-check",
    "demo-reset-services",
    "demo-reset-begin",
    "demo-reset-fence",
    "demo-reset-lift",
    "demo-reset-mark-replacing",
    "demo-reset-mark-removing",
    "demo-reset-create",
    "demo-reset-drop",
    "demo-reset-rename",
    "demo-reset-mark-replaced",
    "demo-reset-initialize",
    "demo-reset-finish",
)


def exclusive(path, value):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(value)


def target():
    result = Target.load(PROFILE)
    if (result.host, result.port, result.database) != ("postgres", 5432, "xsyncrai"):
        raise ValueError("Compose profile must target postgres:5432/xsyncrai")
    return result


def capability_exports(private, t):
    """Write missing capability files for a target. Existing ones must already match."""
    for purpose in CAPABILITIES:
        path = private / f"{purpose}.json"
        payload = dict(
            host=t.host,
            port=t.port,
            database=t.database,
            capability=purpose,
            **t.credentials[purpose],
        )
        if not path.exists():
            exclusive(path, json.dumps(payload) + "\n")
        elif json.loads(path.read_text()) != payload:
            raise ValueError("Existing capability file does not match profile")
    # Readable only through explicit container secret mounts, inside private dir.
    runtime = private / "runtime-workflow.json"
    content = (private / "workflow.json").read_bytes()
    if not runtime.exists():
        exclusive(runtime, content.decode())
        os.chmod(runtime, 0o644)
    elif runtime.read_bytes() != content or runtime.stat().st_mode & 0o777 != 0o644:
        raise ValueError("Workflow runtime capability does not match profile")
    sync_runtime = private / "runtime-sync.json"
    sync_content = (private / "sync.json").read_bytes()
    if not sync_runtime.exists():
        exclusive(sync_runtime, sync_content.decode())
        os.chmod(sync_runtime, 0o644)
    elif (
        sync_runtime.read_bytes() != sync_content
        or sync_runtime.stat().st_mode & 0o777 != 0o644
    ):
        raise ValueError("Sync runtime capability does not match profile")
    service_secret = private / "workflow-service-secret"
    if not service_secret.exists():
        exclusive(service_secret, secrets.token_hex(32) + "\n")
        os.chmod(service_secret, 0o644)
    elif not re.fullmatch(r"[a-f0-9]{64}\n?", service_secret.read_text()):
        raise ValueError("Invalid workflow service secret")
    api_auth = private / "api-auth.json"
    auth_data = (private / "auth.json").read_bytes()
    if not api_auth.exists():
        exclusive(api_auth, auth_data.decode())
        os.chmod(api_auth, 0o644)
    elif api_auth.read_bytes() != auth_data or api_auth.stat().st_mode & 0o777 != 0o644:
        raise ValueError("API capability export does not match auth profile")
    api_app = private / "api-app.json"
    app_data = (private / "app.json").read_bytes()
    if not api_app.exists():
        exclusive(api_app, app_data.decode())
        os.chmod(api_app, 0o644)
    elif api_app.read_bytes() != app_data or api_app.stat().st_mode & 0o777 != 0o644:
        raise ValueError("API business capability does not match app profile")


def prepare(verification=False):
    if (PRIVATE / DEMO_CLAIM).exists():
        raise ValueError("Ordinary preparation refuses a demo private folder")
    PRIVATE.mkdir(mode=0o700, exist_ok=True)
    os.chmod(PRIVATE, 0o700)
    if PROFILE.exists():
        t = target()
    else:
        t = Target.generate("postgres", 5432, "xsyncrai")
        t.save(PROFILE)
    password = PRIVATE / "postgres-password"
    if not password.exists():
        exclusive(password, secrets.token_hex(32))
    capability_exports(PRIVATE, t)
    if verification and not (PRIVATE / "verification").exists():
        exclusive(PRIVATE / "verification", str(uuid.uuid4()))
    print("Private Compose profile ready; no database connection or password rotation")


def connection(t, purpose):
    cred = t.credentials[purpose]
    return psycopg.connect(
        host=t.host,
        port=t.port,
        dbname=t.database,
        user=cred["username"],
        password=cred["password"],
        connect_timeout=5,
    )


def admin_url(t):
    return make_conninfo(
        host=t.host,
        port=t.port,
        dbname=t.database,
        user="postgres",
        password=(PRIVATE / "postgres-password").read_text().strip(),
        connect_timeout=5,
    )


def database_check():
    t = target()
    for purpose, table in [("app", "app.organizations"), ("workflow", "workflow.jobs")]:
        with connection(t, purpose) as conn:
            conn.execute(f"SET LOCAL ROLE xs_{purpose}")
            conn.execute(f"SELECT count(*) FROM {table}").fetchone()
        for forbidden in (
            ["workflow", "evaluation"] if purpose == "app" else ["app", "evaluation"]
        ):
            with connection(t, purpose) as conn:
                conn.execute(f"SET LOCAL ROLE xs_{purpose}")
                try:
                    conn.execute(f"SELECT * FROM {forbidden}.alembic_version")
                except psycopg.errors.InsufficientPrivilege:
                    pass
                else:
                    raise ValueError("Cross-schema access unexpectedly permitted")
    print(
        "PASS database: restricted logins, own-schema queries "
        "and cross-schema/evaluation denial"
    )


def request(url, data=None):
    headers = {"Content-Type": "application/json"}
    if url.startswith("http://frontend:"):
        # Match the browser's allowed loopback Host, while resolving Compose DNS.
        headers["Host"] = "127.0.0.1"
    req = urllib.request.Request(url, data=data, headers=headers)
    with urllib.request.urlopen(req, timeout=10) as response:
        return json.load(response)


def workflow_check():
    response = request("http://workflow:8001/health/ready")
    if response.get("status") != "ready":
        raise ValueError("Durable workflow database/schema/worker unavailable")
    print("PASS workflow: durable database/schema and fresh consumer heartbeat")


def diagnostic():
    payload = dict(
        schema_version="1.0",
        request_id=str(uuid.uuid4()),
        message="  Hello   xSyncrAI  ",
    )
    result = request(
        "http://frontend:5173/api/v1/demo-runs", json.dumps(payload).encode()
    )
    assert result["request_id"] == payload["request_id"]
    assert result["normalized_message"] == "Hello xSyncrAI"
    assert result["steps"] == ["normalize_message", "build_result"]
    assert result["demo"] is True and result["status"] == "completed"
    print("PASS diagnostic: real UI proxy -> application -> workflow correlated result")


def validation_check(timeout=600):
    deadline = time.monotonic() + timeout
    while True:
        try:
            result = request("http://api:8000/health/validation")
            normalizer = request("http://api:8000/health/normalization")
            if result == {"status": "ready"} and normalizer == {"status": "ready"}:
                print(
                    "PASS validation and normalization: live consumers, "
                    "scanner and isolated parsers ready"
                )
                return
        except (OSError, ValueError):
            pass
        if time.monotonic() >= deadline:
            raise ValueError(
                "Validation/normalization unavailable: inspect readiness and API logs"
            )
        time.sleep(2)


def mail_check():
    subject = "xSyncrAI infrastructure check " + str(uuid.uuid4())
    msg = EmailMessage()
    msg["From"], msg["To"], msg["Subject"] = (
        "setup@xsyncrai.test",
        "developer@xsyncrai.test",
        subject,
    )
    msg.set_content("Synthetic local dependency check; no account or code flow.")
    with smtplib.SMTP("mailpit", 1025, timeout=10) as smtp:
        smtp.send_message(msg)
    messages = request("http://mailpit:8025/api/v1/messages")["messages"]
    assert any(m["Subject"] == subject for m in messages)
    print("PASS mail: synthetic SMTP message captured in Mailpit")


def scan(content, host="scanner", timeout=5):
    with socket.create_connection((host, 3310), timeout=timeout) as conn:
        conn.settimeout(timeout)
        conn.sendall(
            b"zINSTREAM\0" + struct.pack("!I", len(content)) + content + b"\0\0\0\0"
        )
        chunks = bytearray()
        while b"\0" not in chunks:
            part = conn.recv(4096)
            if not part:
                break
            chunks.extend(part)
        return bytes(chunks).rstrip(b"\0").decode()


def scanner_check(timeout, host="scanner"):
    deadline = time.monotonic() + timeout
    print(f"Waiting up to {timeout}s for usable scanner signatures...", flush=True)
    while True:
        try:
            result = scan(
                b"Synthetic clean content",
                host,
                min(5, max(0.1, deadline - time.monotonic())),
            )
            if result == "stream: OK":
                break
        except (OSError, UnicodeError):
            pass
        if time.monotonic() >= deadline:
            raise ValueError(
                "Scanner unavailable or signatures not ready; "
                "inspect scanner logs/network/memory"
            )
        time.sleep(min(2, max(0, deadline - time.monotonic())))
    # Standard harmless EICAR test string, assembled only in memory for streaming.
    eicar = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"
    if not scan(eicar, host).endswith(" FOUND"):
        raise ValueError("Scanner did not detect the harmless antivirus test fixture")
    print("PASS scanner: clean content accepted and harmless EICAR test detected")


def sentinel(operation):
    if not (PRIVATE / "verification").exists():
        raise ValueError(
            "Sentinel checks require the harness-created disposable profile"
        )
    value = (PRIVATE / "verification").read_text()
    t = target()
    with psycopg.connect(admin_url(t)) as conn:
        if operation == "seed":
            conn.execute("CREATE TABLE public.localdev_sentinel (value text NOT NULL)")
            conn.execute("INSERT INTO public.localdev_sentinel VALUES (%s)", (value,))
        else:
            assert conn.execute(
                "SELECT value FROM public.localdev_sentinel"
            ).fetchone() == (value,)
    print("PASS database sentinel " + operation)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "operation",
        choices=[
            "prepare",
            "initialize",
            "upgrade",
            "current",
            "check",
            "database",
            "diagnostic",
            "workflow",
            "mail",
            "scanner",
            "validation",
            "seed",
            "retention",
            *DEMO_OPERATIONS,
        ],
    )
    parser.add_argument("--verification", action="store_true")
    parser.add_argument("--history", choices=HISTORIES, default="app")
    parser.add_argument("--scanner-host", default="scanner")
    parser.add_argument("--confirm")
    parser.add_argument("--services", nargs="*", default=[])
    args = parser.parse_args()
    if args.operation in DEMO_OPERATIONS:
        from localdev import demo

        return demo.main(
            args.operation,
            confirm=args.confirm,
            services=args.services,
            origin=os.environ.get("SYNCRAI_DEMO_ORIGIN"),
        )
    try:
        if args.operation == "prepare":
            prepare(args.verification)
        elif args.operation == "initialize":
            t = target()
            initialize(t, admin_url(t))
        elif args.operation == "upgrade":
            migrate(target(), args.history)
        elif args.operation == "current":
            from alembic import command

            command.current(configuration(target(), args.history))
        elif args.operation in ["seed", "retention"]:
            sentinel(args.operation)
        else:
            operations = dict(
                database=database_check,
                diagnostic=diagnostic,
                workflow=workflow_check,
                mail=mail_check,
                validation=lambda: validation_check(
                    int(os.environ.get("SYNCRAI_SCANNER_TIMEOUT", "600"))
                ),
                scanner=lambda: scanner_check(
                    int(os.environ.get("SYNCRAI_SCANNER_TIMEOUT", "600")),
                    args.scanner_host,
                ),
            )
            for name in operations if args.operation == "check" else [args.operation]:
                try:
                    operations[name]()
                except Exception as exc:
                    print(
                        f"FAIL {name}: {type(exc).__name__}; "
                        "inspect this dependency and setup guide",
                        file=sys.stderr,
                    )
                    if isinstance(exc, ValueError) and name == "scanner":
                        print(str(exc), file=sys.stderr)
                    return 1
    except Exception as exc:
        print(
            f"Local environment operation failed ({type(exc).__name__}); "
            "verify private profile, target, permissions and dependency logs.",
            file=sys.stderr,
        )
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
