#!/usr/bin/env python3
"""Disposable demo acceptance (xSyncrAI-021). Never accepts or touches an existing project.

Runs a copy of scripts/demo.sh with only its project and folder constants replaced, against uniquely
named projects that this harness creates and removes by exact name. Fault points are comment lines
in the wrapper, turned into a kill or a planted action only in that copy. Python-level faults are
function arguments, reached only from here through a one-shot container.

Unavailable Docker fails this run; it is never skipped.
"""

import argparse
import hashlib
import json
import os
import re
import secrets
import shlex
import socket
import stat
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

import httpx
import psycopg

ROOT = Path(__file__).resolve().parents[1]
WRAPPER = ROOT / "scripts" / "demo.sh"
PREFIX = "xs021-verify-"
PRIVATE_PY = (
    "from pathlib import Path; from localdev import demo; p = Path('/private'); "
)
RUNTIME = ("app", "auth", "client", "sync", "workflow", "evaluator")
MIGRATORS = ("app_migration", "workflow_migration", "evaluation_migration")
OWNERS = {"alder": "owner@alder-demo.test", "birch": "owner@birch-demo.test"}
RESET_FAULTS = (
    "step-1-started",
    "step-1",
    "step-2",
    "step-3-stopped",
    "step-3",
    "step-4",
    "step-5-counted",
    "step-5",
    "step-6",
    "step-7",
    "step-8",
    "step-9",
    "step-10-marked",
    "step-10",
    "step-11",
    "step-12-started",
)
PASSED = []


class Failure(Exception):
    pass


def passed(name):
    PASSED.append(name)
    print("PASS " + name, flush=True)


def check(condition, name):
    if not condition:
        raise Failure(name)


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def docker_listing():
    def listing(*command):
        result = subprocess.run(
            ["docker", *command], check=True, capture_output=True, text=True
        )
        return sorted(
            line for line in result.stdout.splitlines() if not line.startswith(PREFIX)
        )

    return {
        "containers": listing("ps", "-a", "--format", "{{.Names}}|{{.ID}}|{{.State}}"),
        "volumes": listing("volume", "ls", "--format", "{{.Name}}"),
        "networks": listing("network", "ls", "--format", "{{.Name}}"),
    }


def retained_demo_identity(root=ROOT):
    """Opaque snapshot: retained credentials/output must stay byte-for-byte intact."""
    digest = hashlib.sha256()
    for name in (".env.compose-demo", "output/demo"):
        base = root / name
        paths = [base, *sorted(base.rglob("*"))] if base.is_dir() else [base]
        for path in paths:
            digest.update(str(path.relative_to(root)).encode() + b"\0")
            if path.is_symlink():
                digest.update(b"link:" + os.readlink(path).encode())
            elif path.exists():
                digest.update(str(stat.S_IMODE(path.stat().st_mode)).encode())
                digest.update(b"directory" if path.is_dir() else path.read_bytes())
            else:
                digest.update(b"absent")
    return digest.hexdigest()


class Project:
    def __init__(self, label, run_id, temp):
        self.name = f"{PREFIX}{run_id}-{label}"
        from localdev.owner_acceptance.resources import project_inventory, register

        if os.environ.get("XS_ACCEPTANCE_REGISTRY") and any(
            project_inventory(self.name).values()
        ):
            raise RuntimeError("Acceptance refuses an existing Compose target")
        register("compose", self.name)
        self.base = Path(temp) / label
        self.base.mkdir()
        self.config = self.base / "private"
        self.output = self.base / "output"
        self.ports = {
            name: free_port() for name in ("UI", "API", "WORKFLOW", "DB", "MAIL")
        }
        self.env = {
            k: v
            for k, v in os.environ.items()
            if k not in ("SYNCRAI_CONFIG_DIR", "COMPOSE_PROJECT_NAME", "COMPOSE_FILE")
        }
        self.env.update(
            {f"SYNCRAI_DEMO_{k}_PORT": str(v) for k, v in self.ports.items()}
        )
        self.env["TMPDIR"] = str(self.base)
        self.origin = f"http://127.0.0.1:{self.ports['UI']}"

    # ----- wrapper copy ---------------------------------------------------------------------
    def wrapper_copy(self, faults=None, python=None):
        text = WRAPPER.read_text()
        constants = re.compile(
            r"# demo-constants-begin\n.*?# demo-constants-end\n", re.DOTALL
        )
        replacement = (
            f"PROJECT={shlex.quote(self.name)}\n"
            f"CONFIG_DIR={shlex.quote(str(self.config))}\n"
            f"OUTPUT_DIR={shlex.quote(str(self.output))}\n"
        )
        text, count = constants.subn(replacement, text)
        check(count == 1, "wrapper constants block")
        text, count = re.subn(
            r"^ROOT=.*$",
            f"ROOT={shlex.quote(str(ROOT))}",
            text,
            count=1,
            flags=re.MULTILINE,
        )
        check(count == 1, "wrapper root line")
        if python:
            text, count = re.subn(
                r"^SYNTHETIC_PYTHON=.*$",
                f"SYNTHETIC_PYTHON={shlex.quote(python)}",
                text,
                flags=re.MULTILINE,
            )
            check(count == 1, "wrapper python line")
        for point, action in (faults or {}).items():
            marker = f"# fault-point: {point}\n"
            check(marker in text, f"fault point {point}")
            text = text.replace(marker, action + "\n")
        path = self.base / f"demo-{secrets.token_hex(4)}.sh"
        path.write_text(text)
        path.chmod(0o700)
        return path

    def demo(self, *args, faults=None, python=None, ok=None):
        path = self.wrapper_copy(faults, python)
        result = subprocess.run(  # noqa: PLW1510
            ["sh", str(path), *args],
            env=self.env,
            capture_output=True,
            text=True,
            timeout=900,
        )
        path.unlink()
        self.output_log = (
            getattr(self, "output_log", "") + result.stdout + result.stderr
        )
        if ok is True and result.returncode != 0:
            raise Failure(
                f"{self.name} demo {args}: rc={result.returncode}\n{result.stdout[-1500:]}\n{result.stderr[-1500:]}"
            )
        if ok is False and result.returncode == 0:
            raise Failure(f"{self.name} demo {args}: expected refusal")
        return result

    def kill_at(self, point, *args):
        return self.demo(*args, faults={point: "kill -9 $$"})

    # ----- compose -----------------------------------------------------------------------------
    def compose(self, *args, check_result=True, config=None, input_text=None):
        env = dict(self.env)
        env["SYNCRAI_CONFIG_DIR"] = str(config or self.config)
        for service, name in (
            ("UI", "UI"),
            ("API", "API"),
            ("WORKFLOW", "WORKFLOW"),
            ("DB", "DB"),
            ("MAIL", "MAIL"),
        ):
            env[f"SYNCRAI_{name}_PORT"] = str(self.ports[service])
        result = subprocess.run(  # noqa: PLW1510
            [
                "docker",
                "compose",
                "--project-name",
                self.name,
                "--file",
                str(ROOT / "compose.yaml"),
                *[
                    part
                    for file in getattr(self, "extra_compose_files", [])
                    for part in ("--file", str(file))
                ],
                "--profile",
                "tools",
                *args,
            ],
            env=env,
            input=input_text,
            capture_output=True,
            text=True,
            timeout=900,
        )
        if check_result and result.returncode:
            raise Failure(f"compose {args[:3]} failed: {result.stderr[-1200:]}")
        return result

    def python_step(self, code, *, check_result=False):
        return self.compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--entrypoint",
            "python",
            "admin",
            "-c",
            PRIVATE_PY + code,
            check_result=check_result,
        )

    def services(self):
        return subprocess.run(
            [
                "docker",
                "ps",
                "--filter",
                f"label=com.docker.compose.project={self.name}",
                "--format",
                '{{.Label "com.docker.compose.service"}}',
            ],
            check=True,
            capture_output=True,
            text=True,
        ).stdout.split()

    def remove(self):
        strict = bool(os.environ.get("XS_ACCEPTANCE_RUN"))
        result = self.compose(
            "down",
            "--volumes",
            "--remove-orphans",
            "--rmi",
            "local",
            check_result=False,
        )
        if strict:
            if result.returncode:
                raise RuntimeError("Acceptance Compose cleanup failed")
            from localdev.owner_acceptance.resources import assert_project_removed

            assert_project_removed(self.name)

    # ----- observation --------------------------------------------------------------------------
    def admin_password(self):
        return (self.config / "postgres-password").read_text().strip()

    def db(
        self, database="xsyncrai_demo", user="postgres", password=None, autocommit=True
    ):
        return psycopg.connect(
            host="127.0.0.1",
            port=self.ports["DB"],
            dbname=database,
            user=user,
            password=password or self.admin_password(),
            autocommit=autocommit,
            connect_timeout=5,
        )

    def profile(self):
        return json.loads((self.config / ".env.database-demo.json").read_text())

    def login(self, purpose):
        credential = self.profile()["credentials"][purpose]
        return self.db(user=credential["username"], password=credential["password"])

    def denied(self, purpose):
        try:
            self.login(purpose).close()
        except psycopg.OperationalError as error:
            text = str(error)
            return any(
                reason in text
                for reason in (
                    "permission denied",
                    "not currently accepting",
                    "too many connections",
                    "does not exist",
                    # A login that bootstrap has not created yet cannot authenticate.
                    "password authentication failed",
                )
            )
        return False

    def snapshot(self):
        with self.db() as c:
            tables = c.execute(
                "SELECT schemaname,tablename FROM pg_tables "
                "WHERE schemaname IN ('app','workflow','evaluation') ORDER BY 1,2"
            ).fetchall()
            rows = {}
            for schema, table in tables:
                rows[f"{schema}.{table}"] = sorted(
                    json.dumps(r[0], sort_keys=True, default=str)
                    for r in c.execute(
                        f'SELECT to_jsonb(t) FROM "{schema}"."{table}" t'
                    ).fetchall()
                )
        return rows

    def folder(self, path=None):
        path = Path(path or self.config)
        return {
            p.relative_to(path).as_posix(): (
                stat.S_IMODE(p.lstat().st_mode),
                hashlib.sha256(p.read_bytes()).hexdigest(),
            )
            for p in sorted(path.rglob("*"))
            if p.is_file() and not p.is_symlink()
        }

    def mail_total(self):
        return httpx.get(
            f"http://127.0.0.1:{self.ports['MAIL']}/api/v1/messages?limit=1", timeout=10
        ).json()["total"]

    def state(self):
        """Everything a refused operation must leave alone."""
        return {
            "rows": self.snapshot(),
            "private": self.folder(),
            "output": self.folder(self.output) if self.output.exists() else {},
            "mail": self.mail_total(),
        }

    def assert_reset_finished(self, name):
        with self.db("postgres") as c:
            databases = dict(
                c.execute(
                    "SELECT datname,shobj_description(oid,'pg_database') FROM pg_database WHERE NOT datistemplate"
                ).fetchall()
            )
            claim = json.loads((self.config / "demo-claim.json").read_text())
            check(
                databases.get("xsyncrai_demo") == "xsyncrai-demo:" + claim["token"],
                f"{name}: marked database",
            )
            check(
                "xsyncrai_demo_next" not in databases,
                f"{name}: no leftover replacement",
            )
            allow, limit = c.execute(
                "SELECT datallowconn,datconnlimit FROM pg_database "
                "WHERE datname='xsyncrai_demo'"
            ).fetchone()
            check(allow, f"{name}: fence lifted")
            check(limit == -1, f"{name}: connection limit restored")
        check(
            not (self.config / "reset-state.json").exists(), f"{name}: journal removed"
        )
        check(not (self.config / ".demo-lock").is_symlink(), f"{name}: lock released")
        with self.login("auth") as c:
            check(
                c.execute("SELECT 1").fetchone()[0] == 1,
                f"{name}: runtime login connects",
            )
        with self.db() as c:
            for history, table in (
                ("app", "app.alembic_version"),
                ("workflow", "workflow.alembic_version"),
                ("evaluation", "evaluation.alembic_version"),
            ):
                check(
                    c.execute(f"SELECT count(*) FROM {table}").fetchone()[0] == 1,
                    f"{name}: {history} migrated",
                )

    def write_evidence(self, name="planted"):
        self.compose(
            "exec",
            "-T",
            "api",
            "python",
            "-c",
            f"open('/data/evidence/{name}','w').write('synthetic')",
        )

    def clear_evidence(self):
        self.compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "-v",
            f"{self.name}_evidence:/scan",
            "--entrypoint",
            "sh",
            "admin",
            "-c",
            "rm -f /scan/planted /scan/late",
        )

    def plant_late_file_command(self):
        return (
            f"SYNCRAI_CONFIG_DIR={shlex.quote(str(self.config))} docker compose --project-name {self.name} "
            f"--file {shlex.quote(str(ROOT / 'compose.yaml'))} --profile tools run --rm --no-deps -T "
            f"-v {self.name}_evidence:/scan --entrypoint sh admin -c 'echo late > /scan/late' >/dev/null 2>&1"
        )


# ----- scenarios ---------------------------------------------------------------------------------
def scenario_before_bootstrap(main, temp):
    before = docker_listing()
    absent = str(Path(temp) / "no-python")
    result = main.demo("setup", python=absent, ok=False)
    check("synthetic/.venv" in result.stderr, "missing tools named")
    failing = Path(temp) / "failing-python"
    failing.write_text("#!/bin/sh\nexit 1\n")
    failing.chmod(0o700)
    result = main.demo("setup", python=str(failing), ok=False)
    check("fixture inventory" in result.stderr, "fixture failure named")
    check(not main.config.exists(), "no private folder after step 1 or 2 failure")
    after = docker_listing()
    check(
        before == after and not main.compose("ps", "-a", "-q").stdout.strip(),
        "no Docker resource after step 1 or 2 failure",
    )
    check(
        not subprocess.run(  # noqa: PLW1510
            ["docker", "volume", "ls", "-q", "--filter", f"name={main.name}"],
            capture_output=True,
            text=True,
        ).stdout.strip(),
        "no project volume after step 1 or 2 failure",
    )
    passed(
        "preflight: a dependency or fixture failure leaves no folder, network, volume or container"
    )
    for variable, value in (
        ("SYNCRAI_CONFIG_DIR", "/tmp/other"),
        ("COMPOSE_PROJECT_NAME", "other"),
        ("COMPOSE_FILE", "other.yaml"),
    ):
        main.env[variable] = value
        refused = main.demo("status", ok=False)
        del main.env[variable]
        check("selects another target" in refused.stderr, f"{variable} refused")
    passed("wrong target: environment overrides refuse before any Docker call")


def scenario_permitted_bootstrap(main):
    main.kill_at("preflight-services", "setup")
    claim = json.loads((main.config / "demo-claim.json").read_text())
    check(claim["cluster_identifier"] is None, "claim has no identifier")
    check(not (main.config / "demo-owners.json").exists(), "no password file")
    check(not main.output.exists(), "nothing published")
    with main.db("postgres") as c:
        names = {
            r[0]
            for r in c.execute(
                "SELECT datname FROM pg_database WHERE NOT datistemplate"
            ).fetchall()
        }
        roles = {
            r[0]
            for r in c.execute(
                "SELECT rolname FROM pg_roles WHERE rolname !~ '^pg_'"
            ).fetchall()
        }
    check(names == {"postgres", "xsyncrai"}, "no demo database after bootstrap")
    check(roles == {"postgres"}, "no project role after bootstrap")
    check(main.mail_total() == 0, "no mail after bootstrap")
    services = set(main.services())
    check(
        services == {"postgres", "mailpit", "api", "scanner"},
        "only the current bootstrap services started",
    )
    before = main.folder()
    with main.db("xsyncrai") as c:
        c.execute("SET default_transaction_read_only=on")
        try:
            c.execute("CREATE TABLE read_only_probe(x int)")
            raise Failure("inspection transaction accepted a write")
        except psycopg.errors.ReadOnlySqlTransaction:
            pass
    main.compose("run", "--rm", "--no-deps", "-T", "admin", "demo-bootstrap")
    check(
        before == main.folder(),
        "a repeated bootstrap on an existing folder changes no byte or mode",
    )
    result = main.compose("run", "--rm", "--no-deps", "-T", "admin", "demo-preflight")
    check("fresh" in result.stdout, "pristine cluster classified fresh")
    passed(
        "preflight: a failure after services start leaves exactly the listed bootstrap effects"
    )


def scenario_setup(main):
    result = main.demo("setup", ok=True)
    check(
        "prepared, not submitted" in result.stdout
        and "no intake data is persisted" in result.stdout,
        "status states the limit",
    )
    allowed = {
        "app.users",
        "app.user_credentials",
        "app.organizations",
        "app.memberships",
        "app.account_tokens",
        "app.owner_send_events",
        "app.prelogin_csrf_contexts",
        "app.alembic_version",
        "workflow.alembic_version",
        "evaluation.alembic_version",
        # Current setup starts idle durable workers; liveness is not intake data.
        "app.sync_heartbeats",
        "workflow.workers",
    }
    rows = main.snapshot()
    extra = {table for table, values in rows.items() if values and table not in allowed}
    check(not extra, f"unexpected rows in {extra}")
    check(len(rows) > 50, "catalog-driven table count covers the schema")
    check(
        not rows["app.batches"] and not rows["app.documents"],
        "no intake data persisted",
    )
    passed(
        f"setup: only onboarding and worker-liveness rows are persisted, across {len(rows)} tables"
    )
    with main.db() as c:
        verified = c.execute(
            "SELECT count(*) FROM app.users WHERE verified_at IS NOT NULL"
        ).fetchone()[0]
        consumed = c.execute(
            "SELECT count(*) FROM app.account_tokens WHERE purpose='verify_email' AND consumed_at IS NOT NULL"
        ).fetchone()[0]
        organizations = c.execute("SELECT count(*) FROM app.organizations").fetchone()[
            0
        ]
        memberships = c.execute(
            "SELECT count(*) FROM app.memberships WHERE role='owner' AND revoked_at IS NULL"
        ).fetchone()[0]
        hashes = [
            r[0]
            for r in c.execute(
                "SELECT password_hash FROM app.user_credentials"
            ).fetchall()
        ]
    check(
        verified == 2 and consumed == 2 and organizations == 2 and memberships == 2,
        "two verified owners through consumed tokens",
    )
    check(all(h.startswith("$argon2id$") for h in hashes), "API hashed both passwords")
    check(main.mail_total() == 2, "one verification message per owner")
    passed("setup: two owners verified through the real API and inbox")
    check(
        stat.S_IMODE((main.config / "demo-owners.json").stat().st_mode) == 0o600,
        "password file private",
    )
    manifest = json.loads((main.output / "manifest.json").read_text())
    counts = {
        alias: len(org["files"]) for alias, org in manifest["organizations"].items()
    }
    check(
        counts == {"alder": 7, "birch": 5} and manifest["submitted"] is False,
        "prepared inventory",
    )
    passed(
        "setup: prepared inputs published with the approved inventory, marked not submitted"
    )
    secrets_in_output(main, hashes)


def secrets_in_output(main, extra=()):
    log = main.output_log
    values = list(
        json.loads((main.config / "demo-owners.json").read_text()).values()
    ) + list(extra)
    values.append(main.admin_password())
    values += [c["password"] for c in main.profile()["credentials"].values()]
    check(not any(value in log for value in values), "a secret reached command output")
    check(
        not re.search(r"token=[A-Za-z0-9_-]{43}", log),
        "a verification token reached command output",
    )
    check("$argon2" not in log, "a hash reached command output")
    passed("output: no password, hash, token or credential in captured command output")


def register_unrelated(main):
    prefix = f"http://127.0.0.1:{main.ports['API']}/api/v1/auth/"
    with httpx.Client(timeout=30) as client:
        proof = client.get(prefix + "csrf", headers={"Origin": main.origin}).json()[
            "csrf_token"
        ]
        response = client.post(
            prefix + "register",
            headers={"Origin": main.origin, "X-CSRF-Token": proof},
            json={
                "name": "Unrelated",
                "organization_name": "Unrelated Org",
                "email": "unrelated@other.test",
                "password": "synthetic unrelated account 81",
            },
        )
    return response.status_code


def account_rows(main):
    rows = main.snapshot()
    return {
        t: rows[t]
        for t in (
            "app.users",
            "app.user_credentials",
            "app.organizations",
            "app.memberships",
            "app.account_tokens",
        )
    }


def scenario_repeat(main):
    check(register_unrelated(main) == 202, "unrelated registration")
    before, mail, private, output = (
        account_rows(main),
        main.mail_total(),
        main.folder(),
        main.folder(main.output),
    )
    main.demo("setup", ok=True)
    check(
        before == account_rows(main),
        "accounts unchanged by a repeat run, including the unrelated one",
    )
    check(main.mail_total() == mail, "no mail on a repeat run")
    check(private == main.folder(), "private folder unchanged by a repeat run")
    check(
        output == main.folder(main.output), "prepared bytes identical on a repeat run"
    )
    passed(
        "repeat: IDs, hashes, verification times, unrelated account, inbox and prepared bytes unchanged"
    )


def scenario_isolation(main):
    with main.db() as c:
        ids = {
            alias: c.execute(
                "SELECT u.id,m.organization_id FROM app.users u JOIN app.memberships m ON m.user_id=u.id WHERE email_key=%s",
                (email,),
            ).fetchone()
            for alias, email in OWNERS.items()
        }
    check(ids["alder"][1] != ids["birch"][1], "organizations differ")
    credential = main.profile()["credentials"]["app"]
    user, own = ids["alder"]
    other = ids["birch"][1]

    def scoped(org):
        connection = main.db(
            user=credential["username"],
            password=credential["password"],
            autocommit=False,
        )
        connection.execute("SET LOCAL ROLE xs_app")
        connection.execute(
            "SELECT set_config('xsyncrai.user_id',%s,true)", (str(user),)
        )
        connection.execute(
            "SELECT set_config('xsyncrai.organization_id',%s,true)", (str(org),)
        )
        return connection

    with scoped(own) as c:
        check(
            c.execute(
                "SELECT count(*) FROM app.organizations WHERE id=%s", (own,)
            ).fetchone()[0]
            == 1,
            "own organization readable",
        )
        c.rollback()
    with scoped(other) as c:
        check(
            c.execute(
                "SELECT count(*) FROM app.organizations WHERE id=%s", (other,)
            ).fetchone()[0]
            == 0,
            "other organization hidden",
        )
        check(
            c.execute(
                "SELECT count(*) FROM app.memberships WHERE organization_id=%s",
                (other,),
            ).fetchone()[0]
            == 0,
            "other membership hidden",
        )
        c.rollback()
    with scoped(other) as c:
        try:
            c.execute(
                "INSERT INTO app.batches(id,organization_id,name,created_by) VALUES(gen_random_uuid(),%s,'probe',%s)",
                (other, user),
            )
            raise Failure("batch insert for another organization accepted")
        except psycopg.errors.InsufficientPrivilege:
            c.rollback()
    with main.db() as c:
        check(
            c.execute("SELECT count(*) FROM app.batches").fetchone()[0] == 0,
            "no batch row exists",
        )
    alder, birch = (set(main.folder(main.output / a)) for a in ("alder", "birch"))
    check(
        alder and birch and not (alder & birch - {"plan.json"}),
        "prepared folders list only their own files",
    )
    passed(
        "isolation: real xs_app context denies the other organization, and a batch insert is rolled back"
    )


def modifications():
    """(name, apply SQL, revert SQL, parameters for the alder owner)."""
    return [
        (
            "disabled user",
            "UPDATE app.users SET disabled_at=now() WHERE email_key=%(e)s",
            "UPDATE app.users SET disabled_at=NULL WHERE email_key=%(e)s",
        ),
        (
            "changed name",
            "UPDATE app.users SET display_name='Other' WHERE email_key=%(e)s",
            "UPDATE app.users SET display_name='Alder Demo Owner' WHERE email_key=%(e)s",
        ),
        (
            "changed address",
            "UPDATE app.users SET email_display='OWNER@alder-demo.test' WHERE email_key=%(e)s",
            "UPDATE app.users SET email_display=%(e)s WHERE email_key=%(e)s",
        ),
        (
            "other organization",
            "UPDATE app.organizations SET name='Other' WHERE id=(SELECT organization_id FROM app.memberships m JOIN app.users u ON u.id=m.user_id WHERE email_key=%(e)s)",
            "UPDATE app.organizations SET name='Alder Demo Supply' WHERE id=(SELECT organization_id FROM app.memberships m JOIN app.users u ON u.id=m.user_id WHERE email_key=%(e)s)",
        ),
        (
            "non-owner membership",
            "UPDATE app.memberships SET role='viewer' WHERE user_id=(SELECT id FROM app.users WHERE email_key=%(e)s)",
            "UPDATE app.memberships SET role='owner' WHERE user_id=(SELECT id FROM app.users WHERE email_key=%(e)s)",
        ),
        (
            "revoked membership",
            "UPDATE app.memberships SET revoked_at=now() WHERE user_id=(SELECT id FROM app.users WHERE email_key=%(e)s)",
            "UPDATE app.memberships SET revoked_at=NULL WHERE user_id=(SELECT id FROM app.users WHERE email_key=%(e)s)",
        ),
        (
            "user credential version",
            "UPDATE app.users SET credential_version=2 WHERE email_key=%(e)s",
            "UPDATE app.users SET credential_version=1 WHERE email_key=%(e)s",
        ),
        (
            "changed credential",
            "UPDATE app.user_credentials SET version=2 WHERE user_id=(SELECT id FROM app.users WHERE email_key=%(e)s)",
            "UPDATE app.user_credentials SET version=1 WHERE user_id=(SELECT id FROM app.users WHERE email_key=%(e)s)",
        ),
    ]


def scenario_modified_accounts(main):
    email = OWNERS["alder"]
    parameters = {"e": email}
    for name, apply_sql, revert_sql in modifications():
        with main.db() as c:
            c.execute(apply_sql, parameters)
        before = main.state()
        result = main.demo("accounts", ok=False)
        check(name in result.stderr, f"{name} is named: {result.stderr[-300:]}")
        check(before == main.state(), f"{name}: nothing changed")
        with main.db() as c:
            c.execute(revert_sql, parameters)
    passed(
        "modified accounts: each listed difference refuses both owners and changes nothing"
    )
    with main.db() as c:
        user, _ = c.execute(
            "SELECT u.id,m.organization_id FROM app.users u JOIN app.memberships m ON m.user_id=u.id WHERE email_key=%s",
            (email,),
        ).fetchone()
        birch_org = c.execute(
            "SELECT m.organization_id FROM app.users u JOIN app.memberships m ON m.user_id=u.id WHERE email_key=%s",
            (OWNERS["birch"],),
        ).fetchone()[0]
        c.execute(
            "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(gen_random_uuid(),%s,%s,'owner')",
            (birch_org, user),
        )
    before = main.state()
    result = main.demo("accounts", ok=False)
    check(
        "shared organization" in result.stderr and "membership count" in result.stderr,
        "shared organization named",
    )
    check(before == main.state(), "shared organization: nothing changed")
    with main.db() as c:
        c.execute(
            "DELETE FROM app.memberships WHERE user_id=%s AND organization_id=%s",
            (user, birch_org),
        )
    passed(
        "modified accounts: an extra membership in the other demo organization refuses"
    )


def scenario_credential_drift(main):
    from pwdlib import PasswordHash
    from pwdlib.hashers.argon2 import Argon2Hasher

    hasher = PasswordHash(
        (Argon2Hasher(memory_cost=65536, time_cost=3, parallelism=4),)
    )
    email = OWNERS["alder"]
    with main.db() as c:
        original = c.execute(
            "SELECT password_hash FROM app.user_credentials c JOIN app.users u ON u.id=c.user_id WHERE email_key=%s",
            (email,),
        ).fetchone()[0]
        replacement = hasher.hash("a different synthetic password 81")
        check(
            original[:30].split("$")[:4] == replacement[:30].split("$")[:4],
            "same algorithm and parameters",
        )
        c.execute(
            "UPDATE app.user_credentials SET password_hash=%s WHERE user_id=(SELECT id FROM app.users WHERE email_key=%s)",
            (replacement, email),
        )
    before = main.state()
    result = main.demo("setup", ok=False)
    check("alder: credential mismatch" in result.stderr, "credential mismatch named")
    check(
        before == main.state(),
        "same-algorithm replacement: no row, inbox, file or output change",
    )
    check(
        replacement not in main.output_log and original not in main.output_log,
        "hash not printed",
    )
    with main.db() as c:
        c.execute(
            "UPDATE app.user_credentials SET password_hash=%s WHERE user_id=(SELECT id FROM app.users WHERE email_key=%s)",
            (original, email),
        )
    passed(
        "credential drift: a same-algorithm, same-version replacement refuses with no change"
    )
    path = main.config / "demo-owners.json"
    saved = path.read_text()
    values = json.loads(saved)
    path.write_text(
        json.dumps({**values, "alder": "another saved synthetic value 81"}) + "\n"
    )
    before = main.state()
    result = main.demo("accounts", ok=False)
    check(
        "alder: credential mismatch" in result.stderr
        and "another saved" not in main.output_log,
        "altered saved password refuses",
    )
    check(before == main.state(), "altered saved password: nothing changed")
    path.unlink()
    result = main.demo("accounts", ok=False)
    check("password file missing" in result.stderr, "lost password file refuses")
    check(not path.exists(), "no new password generated")
    path.write_text(saved)
    path.chmod(0o600)
    before_rows = account_rows(main)
    main.demo("accounts", ok=True)
    check(
        before_rows == account_rows(main),
        "an untouched account passes with its credential row unchanged",
    )
    passed(
        "credential drift: an altered or lost saved password refuses, and an untouched account passes"
    )


def scenario_preflight_prohibited(main, temp):
    failing = Path(temp) / "failing-python"
    before = main.state()
    main.demo("setup", python=str(failing), ok=False)
    check(before == main.state(), "fixture failure leaves everything equal")
    (main.config / "reset-state.json").write_text('{"phase":"quiescing","services":[]}')
    (main.config / "reset-state.json").chmod(0o600)
    with_journal = main.state()
    result = main.demo("setup", ok=False)
    check(
        "reset incomplete" in result.stderr and with_journal == main.state(),
        "journal refuses setup",
    )
    (main.config / "reset-state.json").unlink()
    claim = json.loads((main.config / "demo-claim.json").read_text())
    with main.db("postgres") as c:
        c.execute("COMMENT ON DATABASE xsyncrai_demo IS 'xsyncrai-demo:foreign'")
    before = main.state()
    result = main.demo("setup", ok=False)
    check(
        "database marker" in result.stderr and before == main.state(),
        "target failure leaves everything equal",
    )
    with main.db("postgres") as c:
        c.execute(
            f"COMMENT ON DATABASE xsyncrai_demo IS 'xsyncrai-demo:{claim['token']}'"
        )
    passed(
        "preflight: fixture, journal and target failures leave rows, private bytes and modes, inbox and output equal"
    )


def add_sentinels(main):
    with main.db("postgres") as c:
        c.execute("CREATE DATABASE sibling_sentinel")
        c.execute("CREATE ROLE sentinel_role NOLOGIN")
    for database in ("sibling_sentinel", "xsyncrai"):
        with main.db(database) as c:
            c.execute("CREATE TABLE public.sentinel(value text)")
            c.execute("INSERT INTO public.sentinel VALUES('retained')")


def sentinels_intact(main, name):
    for database in ("sibling_sentinel", "xsyncrai"):
        with main.db(database) as c:
            check(
                c.execute("SELECT value FROM public.sentinel").fetchone()[0]
                == "retained",
                f"{name}: {database} sentinel",
            )
    with main.db("postgres") as c:
        check(
            c.execute(
                "SELECT 1 FROM pg_roles WHERE rolname='sentinel_role'"
            ).fetchone(),
            f"{name}: role sentinel",
        )


def scenario_wrong_target(main):
    add_sentinels(main)
    claim_path = main.config / "demo-claim.json"
    original = claim_path.read_text()
    claim = json.loads(original)
    marker = "xsyncrai-demo:" + claim["token"]
    rows = account_rows(main)

    def refused(name, expected):
        result = main.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
        check(
            expected in result.stderr,
            f"{name}: expected {expected}: {result.stderr[-300:]}",
        )
        check(not (main.config / "reset-state.json").exists(), f"{name}: no journal")
        sentinels_intact(main, name)
        check(rows == account_rows(main), f"{name}: demo database unchanged")

    for name, text, expected in (
        ("malformed claim", "{not json", "target proof"),
        (
            "claim without an identifier",
            json.dumps({"token": claim["token"], "cluster_identifier": None}),
            "target proof",
        ),
        (
            "mismatched identifier",
            json.dumps({"token": claim["token"], "cluster_identifier": "1"}),
            "target proof",
        ),
    ):
        claim_path.write_text(text)
        refused(name, expected)
    claim_path.unlink()
    refused("removed claim", "private claim")
    claim_path.write_text(original)
    claim_path.chmod(0o600)
    for name, comment in (
        ("unmarked database", None),
        ("foreign token", "xsyncrai-demo:" + "0" * 64),
        ("disposable marker", "xsyncrai-disposable:" + "0" * 24),
    ):
        with main.db("postgres") as c:
            if comment is None:
                c.execute("COMMENT ON DATABASE xsyncrai_demo IS NULL")
            else:
                c.execute(f"COMMENT ON DATABASE xsyncrai_demo IS '{comment}'")
        refused(name, "target proof")
    with main.db("postgres") as c:
        c.execute(f"COMMENT ON DATABASE xsyncrai_demo IS '{marker}'")
    refused_confirmation = main.demo("reset", "--confirm", "xsyncrai", ok=False)
    check("reset confirmation" in refused_confirmation.stderr, "wrong confirmation")
    usage = main.demo("reset", ok=False)
    check(usage.returncode == 2, "missing confirmation")
    sentinels_intact(main, "confirmation")
    passed(
        "wrong target: claim, identifier, marker and confirmation failures each refuse with sentinels intact"
    )


def scenario_copied_marker(main, neighbor):
    # A wholesale copy of the private folder, on a neighbor cluster whose marker also matches.
    neighbor.config.mkdir(mode=0o700)
    for path in main.config.iterdir():
        if path.is_file():
            target = neighbor.config / path.name
            target.write_bytes(path.read_bytes())
            target.chmod(stat.S_IMODE(path.stat().st_mode))
    claim = json.loads((main.config / "demo-claim.json").read_text())
    neighbor.compose("up", "-d", "--wait", "--wait-timeout", "120", "postgres")
    with neighbor.db("postgres") as c:
        c.execute("CREATE DATABASE xsyncrai_demo")
        c.execute(
            f"COMMENT ON DATABASE xsyncrai_demo IS 'xsyncrai-demo:{claim['token']}'"
        )
    with neighbor.db() as c:
        c.execute("CREATE TABLE public.sentinel(value text)")
        c.execute("INSERT INTO public.sentinel VALUES('retained')")
    result = neighbor.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
    check("target proof" in result.stderr, "copied marker refused")
    with neighbor.db() as c:
        check(
            c.execute("SELECT value FROM public.sentinel").fetchone()[0] == "retained",
            "neighbor sentinel",
        )
    check(
        neighbor.demo("accounts", ok=False).returncode != 0,
        "copied marker refuses accounts",
    )
    passed(
        "wrong target: a copied marker on a neighbor cluster refuses, and its database is unchanged"
    )


def scenario_populated(project):
    project.config.mkdir(mode=0o700)
    project.kill_at("preflight-services", "setup")
    with project.db("xsyncrai") as c:
        c.execute("CREATE TABLE public.sentinel(value text)")
        c.execute("INSERT INTO public.sentinel VALUES('retained')")
    before = project.folder()
    result = project.demo("setup", ok=False)
    check("cluster is not pristine" in result.stderr, "populated cluster refused")
    check(before == project.folder(), "populated cluster: private folder unchanged")
    with project.db("xsyncrai") as c:
        check(
            c.execute("SELECT value FROM public.sentinel").fetchone()[0] == "retained",
            "populated sentinel",
        )
    with project.db("postgres") as c:
        check(
            not c.execute(
                "SELECT 1 FROM pg_database WHERE datname='xsyncrai_demo'"
            ).fetchone(),
            "populated cluster not claimed",
        )
    passed("wrong target: a populated cluster cannot be claimed")


def scenario_first_creation(project):
    project.config.mkdir(mode=0o700)
    project.kill_at("preflight-services", "setup")
    stop = "class Stop(BaseException): pass\ndef fault(point):\n    if point == {point!r}: raise SystemExit(9)\n"
    run = "demo.provision(p, fault)"
    for point in ("after-create", "after-marker", "before-runtime-grant"):
        code = "import sys\n" + stop.format(point=point) + run
        result = project.compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--entrypoint",
            "python",
            "admin",
            "-c",
            "from pathlib import Path\nfrom localdev import demo\np = Path('/private')\n"
            + code,
            check_result=False,
        )
        check(result.returncode == 9, f"fault {point} reached: {result.stderr[-400:]}")
        if point == "after-create":
            reset = project.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
            check(
                "target proof" in reset.stderr,
                "reset refuses an interrupted first creation",
            )
        if point == "before-runtime-grant":
            check(
                all(project.denied(p) for p in RUNTIME),
                "runtime logins denied before the final grant",
            )
            with project.db("postgres") as c:
                roles = {
                    r[0] for r in c.execute("SELECT rolname FROM pg_roles").fetchall()
                }
            check(
                not any(
                    project.profile()["credentials"][p]["username"] in roles
                    for p in RUNTIME
                ),
                "runtime logins not created yet",
            )
            project.db(
                user=project.profile()["credentials"]["app_migration"]["username"],
                password=project.profile()["credentials"]["app_migration"]["password"],
            ).close()
            passed(
                "first creation: runtime logins have no access until initialization has succeeded"
            )
    project.demo("setup", ok=True)
    project.assert_reset_finished("first creation")
    passed("first creation: setup recovers from each interruption")


def scenario_reset_normal(main, neighbor):
    private = main.folder()
    private.pop("auth.json", None)
    running = set(main.services())
    unrelated = main.snapshot()["app.users"]
    check(
        any("unrelated" in row for row in unrelated),
        "unrelated account exists before reset",
    )
    result = main.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
    main.assert_reset_finished("reset")
    sentinels_intact(main, "reset")
    check(not main.snapshot()["app.users"], "demo database replaced")
    check(set(main.services()) == running, "recorded services restarted")
    now = main.folder()
    now.pop("auth.json", None)
    check(private == now, "private folder unchanged by reset")
    with neighbor.db() as c:
        check(
            c.execute("SELECT value FROM public.sentinel").fetchone()[0] == "retained",
            "neighbor project unchanged",
        )
    check("Reset complete" in result.stdout, "reset reports completion")
    check(
        "Removed 1 accounts outside the demo inventory." in result.stdout,
        "reset reports the unrelated account it removed",
    )
    passed(
        "reset: only xsyncrai_demo is replaced; sibling, default, role, neighbor and private sentinels intact"
    )
    passwords = (main.config / "demo-owners.json").read_text()
    main.demo("setup", ok=True)
    check(
        passwords == (main.config / "demo-owners.json").read_text(),
        "same passwords after reset",
    )
    with main.db() as c:
        keys = {r[0] for r in c.execute("SELECT email_key FROM app.users").fetchall()}
        organizations = {
            r[0] for r in c.execute("SELECT name FROM app.organizations").fetchall()
        }
    check(keys == set(OWNERS.values()), "same emails after reset")
    check(
        organizations == {"Alder Demo Supply", "Birch Demo Traders"},
        "same organization names after reset",
    )
    passed("reset: a following setup has the same emails, names and passwords")


def scenario_reset_faults(main):
    for point in RESET_FAULTS:
        result = main.kill_at(point, "reset", "--confirm", "xsyncrai_demo")
        check(result.returncode != 0, f"{point}: fault stopped the wrapper")
        if (main.config / "reset-state.json").exists():
            refused = main.demo("setup", ok=False)
            check(
                "reset incomplete" in refused.stderr,
                f"{point}: setup refuses while the journal exists",
            )
        main.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
        main.assert_reset_finished(point)
        sentinels_intact(main, point)
        print(f"  recovered after a kill at {point}", flush=True)
    passed(
        f"reset recovery: a kill after each of {len(RESET_FAULTS)} points recovers on rerun, with stale locks replaced"
    )
    # Inside the replacement step, where one wrapper call holds several statements.
    for point in ("after-create", "after-marker", "after-revoke"):
        main.kill_at("step-6", "reset", "--confirm", "xsyncrai_demo")
        code = (
            "from pathlib import Path\nfrom localdev import demo\np = Path('/private')\n"
            f"def fault(point):\n    if point == {point!r}: raise SystemExit(9)\n"
            "demo.reset_step(p, 'create', fault=fault)"
        )
        result = main.compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--entrypoint",
            "python",
            "admin",
            "-c",
            code,
            check_result=False,
        )
        check(result.returncode == 9, f"{point} reached: {result.stderr[-400:]}")
        main.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
        main.assert_reset_finished(point)
    passed(
        "reset recovery: interruption between the replacement's create, marker and revoke recovers"
    )


def scenario_runtime_denied(main):
    """Checkpoint: no runtime connection from the rename until post-check and initialization pass."""
    for point in ("step-9", "step-10-marked", "step-10"):
        main.kill_at(point, "reset", "--confirm", "xsyncrai_demo")
        check(
            all(main.denied(p) for p in RUNTIME), f"{point}: every runtime login denied"
        )
        with main.db("postgres") as c:
            acl = c.execute(
                "SELECT datacl::text FROM pg_database WHERE datname='xsyncrai_demo'"
            ).fetchone()[0]
        check(
            acl is not None and not re.search(r"(^|[{,])=[A-Za-z]*c", acl),
            f"{point}: PUBLIC has no connect right",
        )
        main.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
    main.kill_at("step-10", "reset", "--confirm", "xsyncrai_demo")
    for point in (
        "after-migrate-app",
        "after-migrate-evaluation",
        "before-runtime-grant",
    ):
        code = (
            "from pathlib import Path\nfrom localdev import demo\np = Path('/private')\n"
            f"def fault(point):\n    if point == {point!r}: raise SystemExit(9)\n"
            "demo.reset_initialize(p, fault)"
        )
        result = main.compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--entrypoint",
            "python",
            "admin",
            "-c",
            code,
            check_result=False,
        )
        check(result.returncode == 9, f"{point} reached: {result.stderr[-400:]}")
        check(
            all(main.denied(p) for p in RUNTIME),
            f"{point}: every runtime login denied during initialization",
        )
    main.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
    main.assert_reset_finished("runtime denial")
    passed(
        "checkpoint: no runtime login can connect from the rename until post-check and initialization succeed"
    )


REGISTER_HOOK = """
import sys
import httpx
api, origin, email = sys.argv[1:4]
with httpx.Client(timeout=30) as client:
    proof = client.get(api + "csrf", headers={"Origin": origin}).json()["csrf_token"]
    response = client.post(
        api + "register",
        headers={"Origin": origin, "X-CSRF-Token": proof},
        json={
            "name": "Planted",
            "organization_name": "Planted Org",
            "email": email,
            "password": "synthetic planted account 81",
        },
    )
sys.exit(0 if response.status_code == 202 else 7)
"""
COMMIT_HOOK = """
import sys
import psycopg
port, password, email = sys.argv[1:4]
with psycopg.connect(
    host="127.0.0.1", port=int(port), dbname="xsyncrai_demo", user="postgres", password=password
) as c:
    c.execute(
        "INSERT INTO app.users(id,email_display,email_key,display_name) "
        "VALUES(gen_random_uuid(),%s,%s,'Planted')",
        (email, email),
    )
"""


def planted_account(main, email, script):
    """A shell command for a fault point: it fails the wrapper copy if the plant fails."""
    path = main.base / f"hook-{secrets.token_hex(4)}.py"
    path.write_text(script)
    if script is REGISTER_HOOK:
        arguments = [
            f"http://127.0.0.1:{main.ports['API']}/api/v1/auth/",
            main.origin,
            email,
        ]
    else:
        arguments = [str(main.ports["DB"]), main.admin_password(), email]
    command = " ".join(shlex.quote(a) for a in [sys.executable, str(path), *arguments])
    return f"{command} >/dev/null 2>&1 || exit 97"


def removed_line(count):
    return f"Removed {count} accounts outside the demo inventory."


def reset_reports(main, count, name, **options):
    result = main.demo("reset", "--confirm", "xsyncrai_demo", ok=True, **options)
    check(removed_line(count) in result.stdout, f"{name}: {result.stdout[-300:]}")
    main.assert_reset_finished(name)
    with main.db() as c:
        check(
            c.execute("SELECT count(*) FROM app.users").fetchone()[0] == 0,
            f"{name}: every account removed",
        )


def scenario_removal_counts(main):
    # Regression 1: an account committed after reset-begin, before quiescence.
    main.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
    main.demo("setup", ok=True)
    reset_reports(
        main,
        1,
        "account after begin",
        faults={
            "step-2": planted_account(main, "after-begin@other.test", REGISTER_HOOK)
        },
    )
    passed("removal count: an account committed after reset-begin is counted")

    # A commit after services stop, and an open transaction the fence rolls back.
    main.demo("setup", ok=True)
    holder = main.db(autocommit=False)
    holder.execute(
        "INSERT INTO app.users(id,email_display,email_key,display_name) "
        "VALUES(gen_random_uuid(),'open@other.test','open@other.test','Open')"
    )
    reset_reports(
        main,
        2,
        "commit before fence, open transaction",
        faults={
            "step-2": planted_account(main, "before-stop@other.test", REGISTER_HOOK),
            "step-3": planted_account(main, "after-stop@other.test", COMMIT_HOOK),
        },
    )
    holder.close()
    passed(
        "removal count: a commit just before the fence is counted, and an open "
        "transaction it rolls back is not"
    )

    # Regression 2: interrupted release after services restart, then an added account.
    main.demo("setup", ok=True)
    main.write_evidence()
    main.kill_at("before-release-finish", "reset", "--confirm", "xsyncrai_demo")
    journal = json.loads((main.config / "reset-state.json").read_text())
    check(
        journal["unrelated_accounts"] == 0, "first attempt counted no unrelated account"
    )
    check("api" in main.services(), "services restarted before the interruption")
    check(register_named(main, "after-release@other.test") == 202, "added account")
    main.clear_evidence()
    reset_reports(main, 1, "account after interrupted release")
    passed(
        "removal count: an account added after an interrupted release is counted on recovery"
    )

    # The first count survives a crash at each step, without a recount of an empty database.
    for point in (
        "step-4",
        "step-5",
        "step-6",
        "step-7",
        "step-8",
        "step-9",
        "step-10-marked",
        "step-10",
        "step-11",
    ):
        main.demo("setup", ok=True)
        check(register_named(main, "counted@other.test") == 202, f"{point}: account")
        main.kill_at(point, "reset", "--confirm", "xsyncrai_demo")
        reset_reports(main, 1, f"count after a kill at {point}")
        print(f"  count kept after a kill at {point}", flush=True)
    passed("removal count: the count stays correct after a kill at each later step")

    # Inside the fence's own sequence.
    for point in ("after-limit", "after-hold", "after-fence"):
        main.demo("setup", ok=True)
        check(register_named(main, "counted@other.test") == 202, f"{point}: account")
        main.kill_at("step-3", "reset", "--confirm", "xsyncrai_demo")
        code = (
            "from pathlib import Path\nfrom localdev import demo\np = Path('/private')\n"
            f"def fault(point):\n    if point == {point!r}: raise SystemExit(9)\n"
            "demo.reset_step(p, 'fence', fault=fault)"
        )
        result = main.compose(
            "run",
            "--rm",
            "--no-deps",
            "-T",
            "--entrypoint",
            "python",
            "admin",
            "-c",
            code,
            check_result=False,
        )
        check(result.returncode == 9, f"{point} reached: {result.stderr[-300:]}")
        check(all(main.denied(p) for p in RUNTIME), f"{point}: runtime logins denied")
        check(
            "reset incomplete" in main.demo("setup", ok=False).stderr,
            f"{point}: setup refuses",
        )
        reset_reports(main, 1, f"count after a fault at {point}")
    passed(
        "removal count: runtime logins stay denied and the count is right after a fault inside the fence"
    )


def register_named(main, email):
    prefix = f"http://127.0.0.1:{main.ports['API']}/api/v1/auth/"
    with httpx.Client(timeout=30) as client:
        proof = client.get(prefix + "csrf", headers={"Origin": main.origin}).json()[
            "csrf_token"
        ]
        return client.post(
            prefix + "register",
            headers={"Origin": main.origin, "X-CSRF-Token": proof},
            json={
                "name": "Planted",
                "organization_name": "Planted Org",
                "email": email,
                "password": "synthetic planted account 81",
            },
        ).status_code


def admin_step(main, step, *extra):
    return main.compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "admin",
        step,
        "--confirm",
        "xsyncrai_demo",
        *extra,
        check_result=False,
    )


def scenario_races(main):
    main.demo("setup", ok=True)
    # A file before the final count refuses and releases.
    main.write_evidence()
    before = main.snapshot()
    running = set(main.services())
    result = main.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
    check(
        "1 evidence files exist" in result.stderr and "unchanged" in result.stderr,
        "evidence refusal named",
    )
    check("planted" not in result.stderr, "file names are not reported")
    main.assert_reset_finished("evidence refusal")
    check(before == main.snapshot(), "evidence refusal: database unchanged")
    check(set(main.services()) == running, "evidence refusal: services restored")
    check(
        main.compose(
            "exec", "-T", "api", "test", "-f", "/data/evidence/planted"
        ).returncode
        == 0,
        "evidence refusal: file remains",
    )
    passed(
        "race: a file before the final count refuses and releases, and the file remains"
    )
    # An incomplete release keeps the journal.
    for point in ("after-lift", "before-release-finish"):
        main.kill_at(point, "reset", "--confirm", "xsyncrai_demo")
        check(
            (main.config / "reset-state.json").exists(),
            f"{point}: journal kept when release is incomplete",
        )
        check(
            "reset incomplete" in main.demo("setup", ok=False).stderr,
            f"{point}: setup refuses",
        )
        again = main.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
        check("unchanged" in again.stderr, f"{point}: rerun refuses and releases")
        main.assert_reset_finished(point)
        check(before == main.snapshot(), f"{point}: database unchanged")
    passed(
        "checkpoint: the journal stays until an interrupted release completes on rerun"
    )
    main.clear_evidence()

    # An open transaction ends at the fence, and later logins are denied.
    writer = main.login("auth")
    holder = main.db(autocommit=False)
    holder.execute("UPDATE app.organizations SET name='uncommitted'")
    main.compose("stop", "api", "workflow", "frontend")
    check(
        admin_step(
            main, "demo-reset-begin", "--services", "api", "workflow", "frontend"
        ).returncode
        == 0,
        "begin",
    )
    check(admin_step(main, "demo-reset-fence").returncode == 0, "fence")
    try:
        holder.execute("SELECT 1")
        raise Failure("session survived the fence")
    except psycopg.OperationalError:
        pass
    try:
        writer.execute("SELECT 1")
        raise Failure("runtime session survived the fence")
    except psycopg.OperationalError:
        pass
    check(
        all(main.denied(p) for p in RUNTIME), "capability logins denied after the fence"
    )
    passed("race: open sessions end at the fence, and capability logins are denied")
    # A restarted API cannot reach the database, and the repeated quiet check refuses.
    main.compose("start", "api")
    time.sleep(3)
    check(
        register_unrelated_blocked(main), "restarted API creates nothing while fenced"
    )
    # The rerun stops that API itself, so a file is what makes it refuse and release here.
    main.write_evidence()
    result = main.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
    check(
        "1 evidence files exist" in result.stderr and "unchanged" in result.stderr,
        "rerun releases",
    )
    main.assert_reset_finished("restart race")
    main.clear_evidence()
    rows = main.snapshot()
    check(
        not any("uncommitted" in r for r in rows["app.organizations"]),
        "open transaction rolled back",
    )
    check(
        not any("blocked@" in r for r in rows["app.users"]),
        "no row from a restarted API",
    )
    check(before == rows, "restart race: database unchanged after release")
    passed("race: a restarted API creates no row, and its transaction rolled back")
    # A service started after the fence, inside the wrapper's own sequence.
    start = (
        f"SYNCRAI_CONFIG_DIR={shlex.quote(str(main.config))} docker compose --project-name {main.name} "
        f"--file {shlex.quote(str(ROOT / 'compose.yaml'))} --profile tools start api >/dev/null 2>&1"
    )
    result = main.demo(
        "reset", "--confirm", "xsyncrai_demo", faults={"step-4": start}, ok=False
    )
    check(
        "another writer is running" in result.stderr and "unchanged" in result.stderr,
        "API started after the fence refuses",
    )
    main.assert_reset_finished("started after fence")
    check(before == main.snapshot(), "started after fence: database unchanged")
    passed(
        "race: a service started after the fence fails the repeated check, and reset releases"
    )
    # A running one-shot container mounting an evidence volume.
    holder_container = f"{main.name}-holder"
    subprocess.run(
        [
            "docker",
            "run",
            "-d",
            "--rm",
            "--name",
            holder_container,
            "-v",
            f"{main.name}_evidence:/held",
            "postgres:18.6",
            "sleep",
            "600",
        ],
        check=True,
        capture_output=True,
    )
    try:
        result = main.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
        check(
            "another writer is running" in result.stderr
            and "unchanged" in result.stderr,
            "other mounting container refuses",
        )
    finally:
        subprocess.run(
            ["docker", "rm", "-f", "-v", holder_container],
            check=True,
            capture_output=True,
        )
    main.assert_reset_finished("mounting container")
    check(before == main.snapshot(), "mounting container: database unchanged")
    passed(
        "race: any running container that mounts an evidence volume refuses, and reset releases"
    )
    # A file between the final count and the drop.
    result = main.demo(
        "reset",
        "--confirm",
        "xsyncrai_demo",
        faults={"step-5": main.plant_late_file_command()},
        ok=False,
    )
    check(
        "evidence files appeared" in result.stderr,
        f"late file caught: {result.stderr[-300:]}",
    )
    check((main.config / "reset-state.json").exists(), "late file: journal kept")
    check(all(main.denied(p) for p in RUNTIME), "late file: access withheld")
    again = main.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
    check("evidence files appeared" in again.stderr, "late file: rerun stays refused")
    check(
        "reset incomplete" in main.demo("setup", ok=False).stderr,
        "late file: setup refuses",
    )
    main.clear_evidence()
    main.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
    main.assert_reset_finished("late file")
    passed(
        "race: a file after the final count is caught, access stays withheld, and rerun refuses until it is gone"
    )
    # Prepared transactions need a server setting, so this runs on the disposable cluster only.
    main.demo("setup", ok=True)
    with main.db("postgres") as c:
        c.execute("ALTER SYSTEM SET max_prepared_transactions=5")
    main.compose("restart", "postgres")
    main.compose("up", "-d", "--wait", "postgres")
    before = None
    prepared = main.db(autocommit=False)
    prepared.execute("UPDATE app.organizations SET name='prepared'")
    prepared.execute("PREPARE TRANSACTION 'demo_probe'")
    prepared.close()
    result = main.demo("reset", "--confirm", "xsyncrai_demo", ok=False)
    check(
        "database fence" in result.stderr and "unchanged" in result.stderr,
        f"prepared transaction refuses: {result.stderr[-300:]}",
    )
    check(
        not (main.config / "reset-state.json").exists(),
        "prepared transaction: released",
    )
    with main.db() as c:
        c.execute("ROLLBACK PREPARED 'demo_probe'")
        check(
            c.execute(
                "SELECT count(*) FROM app.organizations WHERE name='prepared'"
            ).fetchone()[0]
            == 0,
            "prepared transaction rolled back",
        )
    passed(
        "race: a prepared transaction refuses before any destructive statement, and reset releases"
    )
    # Single operator.
    holder_process = subprocess.Popen(["sleep", "120"])
    try:
        host = socket.gethostname()
        started = subprocess.run(  # noqa: PLW1510
            [
                "sh",
                "-c",
                f"LC_ALL=C ps -o lstart= -p {holder_process.pid} | sed 's/^ *//;s/ *$//;s/[: ]/_/g'",
            ],
            capture_output=True,
            text=True,
        ).stdout.strip()
        lock = main.config / ".demo-lock"
        lock.symlink_to(f"{host}:{holder_process.pid}:{started}")
        for command in (
            ("reset", "--confirm", "xsyncrai_demo"),
            ("setup",),
            ("accounts",),
            ("down",),
        ):
            result = main.demo(*command, ok=False)
            check("busy" in result.stderr, f"{command[0]} gets busy")
            check(
                lock.is_symlink()
                and os.readlink(lock).startswith(f"{host}:{holder_process.pid}:"),
                f"{command[0]}: live lock kept",
            )
    finally:
        holder_process.kill()
        holder_process.wait()
    lock.unlink()
    passed(
        "checkpoint: a live holder keeps its lock, and each concurrent command gets busy"
    )


def register_unrelated_blocked(main):
    prefix = f"http://127.0.0.1:{main.ports['API']}/api/v1/auth/"
    with httpx.Client(timeout=30) as client:
        response = client.get(prefix + "csrf", headers={"Origin": main.origin})
    return response.status_code == 503


def stop_command(project, service):
    return (
        f"SYNCRAI_CONFIG_DIR={shlex.quote(str(project.config))} docker compose --project-name {project.name} "
        f"--file {shlex.quote(str(ROOT / 'compose.yaml'))} --profile tools stop {service} >/dev/null 2>&1"
    )


def scenario_mail_and_api_failures(project):
    project.config.mkdir(mode=0o700)
    project.kill_at("before-owners", "setup")
    # The command starts Mailpit itself, so it is stopped after that point.
    result = project.demo(
        "accounts", faults={"before-owners": stop_command(project, "mailpit")}, ok=False
    )
    with project.db() as c:
        states = dict(
            c.execute(
                "SELECT email_key,verified_at IS NOT NULL FROM app.users"
            ).fetchall()
        )
    check(
        len(states) == 2 and not any(states.values()),
        f"inbox stopped: owners stay unverified: {states}",
    )
    check(
        "not verified" in result.stderr and "local inbox unavailable" in result.stdout,
        "inbox stopped: reported",
    )
    passed(
        "partial failure: with the inbox stopped, owners stay unverified and the command fails"
    )
    project.compose("up", "-d", "--wait", "mailpit")
    # A real request starts the resend limit for one owner, so the next run must report the wait.
    prefix = f"http://127.0.0.1:{project.ports['API']}/api/v1/auth/"
    with httpx.Client(timeout=30) as client:
        proof = client.get(prefix + "csrf", headers={"Origin": project.origin}).json()[
            "csrf_token"
        ]
        response = client.post(
            prefix + "verification/request",
            headers={"Origin": project.origin, "X-CSRF-Token": proof},
            json={"email": OWNERS["alder"]},
        )
    check(response.status_code == 202, "direct verification request")
    with project.db() as c:
        ids = {r[0] for r in c.execute("SELECT id FROM app.users").fetchall()}
    limited = project.demo("accounts", ok=False)
    check(
        "alder: unverified (no new verification message; retry after about 60 seconds"
        in limited.stdout,
        "wait reported",
    )
    check("birch: verified" in limited.stdout, "the other owner still advances")
    passed(
        "partial failure: a rerun inside the resend limit fails and reports the wait, without blocking the other owner"
    )
    time.sleep(65)
    project.demo("accounts", ok=True)
    with project.db() as c:
        final = dict(
            c.execute(
                "SELECT email_key,verified_at IS NOT NULL FROM app.users"
            ).fetchall()
        )
        after = {r[0] for r in c.execute("SELECT id FROM app.users").fetchall()}
        duplicates = c.execute("SELECT count(*) FROM app.organizations").fetchone()[0]
    check(
        all(final.values()) and len(final) == 2 and ids == after and duplicates == 2,
        "recovery: no duplicates",
    )
    passed("partial failure: a later rerun verifies both owners with no duplicates")


def scenario_api_stops_between_owners(project):
    project.config.mkdir(mode=0o700)
    project.kill_at("before-owners", "setup")
    code = (
        "from pathlib import Path\nimport subprocess\nfrom localdev import demo\nfrom localdev.demo_inventory import OWNERS\n"
        "p = Path('/private')\n_, states = demo.preflight(p)\npasswords = demo.read_passwords(p)\n"
        "o = demo.Onboarding(demo.Http(), __import__('os').environ['SYNCRAI_DEMO_ORIGIN'])\n"
        "o.register(OWNERS[0], passwords['alder'])\no.verify(OWNERS[0])\n"
    )
    result = project.compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "-e",
        f"SYNCRAI_DEMO_ORIGIN={project.origin}",
        "--entrypoint",
        "python",
        "admin",
        "-c",
        code,
        check_result=False,
    )
    check(result.returncode == 0, f"first owner onboarded: {result.stderr[-300:]}")
    project.compose("stop", "api")
    refused = project.demo(
        "accounts",
        faults={"before-owners": stop_command(project, "api")},
        ok=False,
    )
    check(
        "not verified" in refused.stderr,
        f"API stopped: reported: {refused.stderr[-300:]}",
    )
    with project.db() as c:
        rows = dict(c.execute("SELECT email_key,id::text FROM app.users").fetchall())
    check(
        set(rows) == {OWNERS["alder"]}, "API stopped: first owner intact, second absent"
    )
    project.demo("accounts", ok=True)
    with project.db() as c:
        after = dict(c.execute("SELECT email_key,id::text FROM app.users").fetchall())
        check(
            c.execute(
                "SELECT count(*) FROM app.users WHERE verified_at IS NOT NULL"
            ).fetchone()[0]
            == 2,
            "both verified",
        )
    check(
        after[OWNERS["alder"]] == rows[OWNERS["alder"]] and len(after) == 2,
        "rerun creates the second owner without changing the first",
    )
    passed(
        "partial failure: the API stopping between owners recovers on rerun, with the first owner unchanged"
    )


def scenario_boundaries(main, ordinary):
    ordinary.config.mkdir(mode=0o700)
    ordinary.compose("build", "admin")
    ordinary.compose("run", "--rm", "--no-deps", "-T", "admin", "prepare")
    ordinary.compose("up", "-d", "--wait", "--wait-timeout", "120", "postgres")
    ordinary.compose("run", "--rm", "--no-deps", "-T", "admin", "initialize")

    def schema(project, database, prefix):
        dump = project.compose(
            "exec",
            "-T",
            "postgres",
            "pg_dump",
            "-U",
            "postgres",
            "-s",
            "--restrict-key=fixed",
            database,
        ).stdout
        return dump.replace(prefix, "xs_LOGIN_")

    def roles(project, database, prefix):
        with project.db(database) as c:
            rows = c.execute(
                "SELECT rolname,rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolinherit,rolreplication,rolbypassrls "
                "FROM pg_roles WHERE rolname LIKE 'xs_%%' ORDER BY rolname"
            ).fetchall()
            members = c.execute(
                "SELECT child.rolname,parent.rolname,m.inherit_option,m.set_option,m.admin_option FROM pg_auth_members m "
                "JOIN pg_roles parent ON parent.oid=m.roleid JOIN pg_roles child ON child.oid=m.member "
                "WHERE child.rolname LIKE 'xs_%%' ORDER BY 1,2"
            ).fetchall()
            database_acl = c.execute(
                "SELECT datacl::text FROM pg_database WHERE datname=%s", (database,)
            ).fetchone()[0]
        replace = lambda value: (
            value.replace(prefix, "xs_LOGIN_") if isinstance(value, str) else value
        )
        return (
            sorted(tuple(replace(v) for v in row) for row in rows),
            sorted(tuple(replace(v) for v in row) for row in members),
            sorted(replace(item) for item in database_acl.strip("{}").split(",")),
        )

    check(
        schema(main, "xsyncrai_demo", "xs_xsyncrai_demo_")
        == schema(ordinary, "xsyncrai", "xs_xsyncrai_"),
        "schema equals an ordinary initialization",
    )
    left = roles(main, "xsyncrai_demo", "xs_xsyncrai_demo_")
    right = roles(ordinary, "xsyncrai", "xs_xsyncrai_")
    check(
        left[0] == right[0] and left[1] == right[1],
        "roles and memberships equal an ordinary initialization",
    )
    normalize = lambda acl: sorted(re.sub(r"/[a-z_]+$", "", item) for item in acl)
    check(
        normalize(left[2]) == normalize(right[2]),
        f"database grants equal an ordinary initialization: {left[2]} {right[2]}",
    )
    passed(
        "boundaries: schema, roles, memberships and grants match a fresh ordinary initialization"
    )
    claim_before = main.folder()
    refused = main.compose(
        "run", "--rm", "--no-deps", "-T", "admin", "prepare", check_result=False
    )
    check(
        refused.returncode != 0 and claim_before == main.folder(),
        "ordinary prepare refuses a demo folder without writing",
    )
    passed("boundaries: ordinary preparation refuses a demo folder and writes nothing")
    with ordinary.db("xsyncrai") as c:
        names = {r[0] for r in c.execute("SELECT datname FROM pg_database").fetchall()}
    check(
        "xsyncrai_demo" not in names
        and not (ordinary.config / "demo-claim.json").exists(),
        "ordinary initialization creates no demo material",
    )
    wrong = ordinary.compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "admin",
        "demo-reset-check",
        "--confirm",
        "xsyncrai_demo",
        check_result=False,
    )
    check(
        wrong.returncode == 3 and "ordinary profile" in wrong.stderr,
        "demo operations refuse an ordinary folder",
    )
    passed(
        "boundaries: demo operations refuse an ordinary folder, and ordinary startup creates no demo material"
    )
    verify = main.compose(
        "run",
        "--rm",
        "--no-deps",
        "-T",
        "--entrypoint",
        "python",
        "admin",
        "-c",
        "from localdev import demo\nfrom pwdlib import PasswordHash\nfrom pwdlib.hashers.argon2 import Argon2Hasher\n"
        "h = PasswordHash((Argon2Hasher(memory_cost=65536, time_cost=3, parallelism=4),)).hash('a synthetic password 81')\n"
        "assert demo.password_verifies('a synthetic password 81', h)\nassert not demo.password_verifies('other', h)\n",
        check_result=False,
    )
    check(verify.returncode == 0, f"pwdlib in the admin image: {verify.stderr[-300:]}")
    passed(
        "boundaries: the built admin image verifies an Argon2id hash with no image change"
    )


SCENARIOS = (
    "bootstrap",
    "setup",
    "isolation",
    "modified",
    "credential",
    "preflight",
    "wrong-target",
    "neighbor",
    "populated",
    "first-creation",
    "reset",
    "faults",
    "denied",
    "races",
    "counts",
    "failures",
    "boundaries",
)


def run(only):
    def want(name):
        return not only or name in only

    run_id = secrets.token_hex(4)
    before = docker_listing()
    retained_before = retained_demo_identity()
    projects = []
    with tempfile.TemporaryDirectory(prefix="xs021-verify-") as temp:

        def project(label):
            created = Project(label, run_id, temp)
            projects.append(created)
            return created

        main = project("main")
        neighbor = project("neighbor")
        try:
            failing = Path(temp) / "failing-python"
            scenario_before_bootstrap(main, temp)
            main.config.mkdir(mode=0o700)
            scenario_permitted_bootstrap(main)
            scenario_setup(main)
            scenario_repeat(main)
            if want("isolation"):
                scenario_isolation(main)
            if want("modified"):
                scenario_modified_accounts(main)
            if want("credential"):
                scenario_credential_drift(main)
            if want("preflight"):
                check(failing.exists(), "failing tool")
                scenario_preflight_prohibited(main, temp)
            scenario_wrong_target(main)
            if want("neighbor"):
                scenario_copied_marker(main, neighbor)
            else:
                neighbor.config.mkdir(mode=0o700)
                (neighbor.config / "postgres-password").write_text(
                    main.admin_password()
                )
                (neighbor.config / "api-auth.json").write_text("{}")
                (neighbor.config / "api-app.json").write_text("{}")
                neighbor.compose("up", "-d", "--wait", "postgres")
                with neighbor.db("postgres") as c:
                    c.execute("CREATE DATABASE xsyncrai_demo")
                with neighbor.db() as c:
                    c.execute("CREATE TABLE public.sentinel(value text)")
                    c.execute("INSERT INTO public.sentinel VALUES('retained')")
            if want("populated"):
                scenario_populated(project("populated"))
            if want("first-creation"):
                scenario_first_creation(project("first"))
            if want("failures"):
                scenario_mail_and_api_failures(project("mail"))
                scenario_api_stops_between_owners(project("api"))
            scenario_reset_normal(main, neighbor)
            if want("faults"):
                scenario_reset_faults(main)
            if want("denied"):
                scenario_runtime_denied(main)
            if want("races"):
                scenario_races(main)
            if want("counts"):
                scenario_removal_counts(main)
            main.demo("reset", "--confirm", "xsyncrai_demo", ok=True)
            main.demo("setup", ok=True)
            if want("boundaries"):
                scenario_boundaries(main, project("ordinary"))
            secrets_in_output(main)
        finally:
            for created in projects:
                created.remove()
    after = docker_listing()
    check(before == after, f"resources outside this run changed:\n{before}\n{after}")
    check(
        retained_demo_identity() == retained_before,
        "retained demo material is unchanged",
    )
    passed(
        "harness: ordinary and other resources are identical before and after, retained demo material is unchanged and no real demo target was used"
    )
    leftovers = subprocess.run(
        ["docker", "ps", "-a", "-q", "--filter", f"name={PREFIX}{run_id}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    check(not leftovers, "no harness container left")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--only",
        nargs="*",
        choices=SCENARIOS,
        default=[],
        help="run the core flow plus these scenarios",
    )
    args = parser.parse_args()
    try:
        subprocess.run(["docker", "info"], check=True, capture_output=True, timeout=30)
    except (OSError, subprocess.SubprocessError):
        print(
            "FAIL Docker is unavailable; this acceptance run cannot be skipped",
            file=sys.stderr,
        )
        return 1
    try:
        run(set(args.only))
    except Failure as failure:
        print(f"FAIL {failure}", file=sys.stderr)
        return 1
    except Exception:  # noqa: BLE001
        # Details can hold paths but no credential; connection strings are not printed by psycopg errors here.
        traceback.print_exc()
        return 1
    print(f"{len(PASSED)} acceptance checks passed", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
