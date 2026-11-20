"""Demo target proof, private state, contained reset steps and normal-flow onboarding.

Runs in the one-shot admin container. Only `scripts/demo.sh` calls it, with a fixed
project. The target is fixed here too: nothing below accepts a host, port, database or
URL. Refusals name a failed check and never print a value. See design D2, D3, D6, D7.
"""

import json
import os
import re
import secrets
import sys
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

import psycopg
from database.manage import migrate
from database.provision import bootstrap, initialization_authority
from database.settings import OWNERS as MIGRATORS
from database.settings import Target
from psycopg import sql

from localdev import manage
from localdev.demo_inventory import OWNERS

DATABASE = "xsyncrai_demo"
REPLACEMENT = "xsyncrai_demo_next"
HOST = "postgres"
PORT = 5432
MAINTENANCE = "postgres"
DEFAULT_DATABASES = {"postgres", "xsyncrai"}
MARKER_PREFIX = "xsyncrai-demo:"
ADVISORY_KEY = 55150210

CLAIM = "demo-claim.json"
PROFILE = ".env.database-demo.json"
ORDINARY_PROFILE = ".env.database-compose.json"
PASSWORDS = "demo-owners.json"
JOURNAL = "reset-state.json"
LOCK_NAMES = {".demo-lock", ".demo-lock.takeover"}

PHASES = ("quiescing", "removing-files", "replacing", "replaced")
RESTARTABLE = ("api", "workflow", "workflow-worker", "sync-worker", "frontend")
TOKEN_PATTERN = re.compile(r"[0-9a-f]{32,}")
MAIL_TOKEN = re.compile(r"/verify-email#token=([A-Za-z0-9_-]{43})")
FENCE_WAIT_SECONDS = 10
MAIL_WAIT_SECONDS = 8

PREPARED_NOTICE = (
    "Input files are prepared, not submitted, and no intake data is persisted. "
    "Login, intake, case handling and end-to-end workflows are not provided here."
)


class Refusal(Exception):
    """A failed safety check. The message is a check name and holds no value."""


def private_dir():
    return manage.PRIVATE


# ----- private state ----------------------------------------------------------------
def _private_file(path, check):
    if path.is_symlink() or not path.is_file():
        raise Refusal(check)
    if path.stat().st_mode & 0o077:
        raise Refusal(check)
    return path


def read_json_file(path, check):
    try:
        return json.loads(_private_file(path, check).read_text())
    except (OSError, ValueError):
        raise Refusal(check) from None


@dataclass(frozen=True)
class Claim:
    token: str
    cluster_identifier: str | None

    @property
    def marker(self):
        return MARKER_PREFIX + self.token


def read_claim(private):
    value = read_json_file(private / CLAIM, "private claim")
    if not isinstance(value, dict) or set(value) != {"token", "cluster_identifier"}:
        raise Refusal("private claim")
    token, identifier = value["token"], value["cluster_identifier"]
    if not isinstance(token, str) or not TOKEN_PATTERN.fullmatch(token):
        raise Refusal("private claim")
    if identifier is not None and not (
        isinstance(identifier, str) and identifier.isdigit()
    ):
        raise Refusal("private claim")
    return Claim(token, identifier)


def _replace_private(path, value):
    """Atomic private write: a crash leaves the old or the new file, never part."""
    temporary = path.with_name(path.name + ".tmp")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as stream:
        stream.write(json.dumps(value) + "\n")
        stream.flush()
        os.fsync(stream.fileno())
    os.replace(temporary, path)


def record_cluster(private, claim, identifier):
    _replace_private(
        private / CLAIM, {"token": claim.token, "cluster_identifier": identifier}
    )
    return Claim(claim.token, identifier)


def _entries(private):
    return {p.name for p in private.iterdir()} - LOCK_NAMES


def bootstrap_private(private):
    """Permitted bootstrap effect (design D6, class B). Never rewrites a file."""
    entries = _entries(private)
    if ORDINARY_PROFILE in entries:
        raise Refusal("ordinary profile")
    if not entries:
        manage.exclusive(
            private / CLAIM,
            json.dumps({"token": secrets.token_hex(32), "cluster_identifier": None})
            + "\n",
        )
    elif CLAIM not in entries:
        raise Refusal("private claim")
    claim = read_claim(private)
    profile = private / PROFILE
    required = [profile, private / "postgres-password", private / "api-auth.json"]
    if claim.cluster_identifier is not None:
        if not all(path.exists() for path in required):
            raise Refusal("private folder incomplete")
        target = load_target(private)
        manage.capability_exports(private, target)
        return
    if not profile.exists():
        Target.generate(HOST, PORT, DATABASE).save(profile)
    target = load_target(private)
    password = private / "postgres-password"
    if not password.exists():
        manage.exclusive(password, secrets.token_hex(32))
    try:
        manage.capability_exports(private, target)
    except ValueError:
        raise Refusal("private folder inconsistent") from None


def load_target(private):
    if (private / ORDINARY_PROFILE).exists():
        raise Refusal("ordinary profile")
    path = private / PROFILE
    if not path.is_file():
        raise Refusal("target identity")
    try:
        target = Target.load(path)
    except (OSError, ValueError, TypeError):
        raise Refusal("target identity") from None
    if (target.host, target.port, target.database) != (HOST, PORT, DATABASE):
        raise Refusal("target identity")
    return target


def read_journal(private):
    path = private / JOURNAL
    if not path.exists() and not path.is_symlink():
        return None
    value = read_json_file(path, "reset journal")
    if (
        not isinstance(value, dict)
        or set(value) != {"phase", "services", "unrelated_accounts"}
        or value["phase"] not in PHASES
        or not (
            value["unrelated_accounts"] is None
            or type(value["unrelated_accounts"]) is int
        )
        or not isinstance(value["services"], list)
        or not set(value["services"]) <= set(RESTARTABLE)
    ):
        raise Refusal("reset journal")
    return value


def write_journal(private, phase, services, unrelated_accounts):
    _replace_private(
        private / JOURNAL,
        {
            "phase": phase,
            "services": services,
            "unrelated_accounts": unrelated_accounts,
        },
    )


def read_passwords(private):
    """Saved passwords by alias, or None if absent. A partial file refuses."""
    path = private / PASSWORDS
    if not path.exists() and not path.is_symlink():
        return None
    value = read_json_file(path, "password file")
    aliases = {owner.alias for owner in OWNERS}
    if (
        not isinstance(value, dict)
        or set(value) != aliases
        or not all(isinstance(v, str) and v for v in value.values())
    ):
        raise Refusal("password file")
    return value


def generate_passwords(private):
    passwords = {owner.alias: secrets.token_urlsafe(24)[:32] for owner in OWNERS}
    manage.exclusive(private / PASSWORDS, json.dumps(passwords) + "\n")
    return passwords


# ----- proof over observed facts ----------------------------------------------------
@dataclass(frozen=True)
class DatabaseFact:
    comment: str | None
    allow_connections: bool
    connection_limit: int = -1


@dataclass(frozen=True)
class Facts:
    cluster_identifier: str
    databases: dict
    roles: frozenset
    defaults_clean: bool


def identifier_matches(claim, facts):
    return (
        claim.cluster_identifier is not None
        and claim.cluster_identifier == facts.cluster_identifier
    )


def prove_main(claim, facts, *, allow_fence=False):
    """Every D2 proof for an existing database. Absent or different refuses."""
    if not identifier_matches(claim, facts):
        raise Refusal("cluster identifier")
    main = facts.databases.get(DATABASE)
    if main is None:
        raise Refusal("target database")
    if main.comment != claim.marker:
        raise Refusal("database marker")
    if not allow_fence and (not main.allow_connections or main.connection_limit != -1):
        raise Refusal("reset fence without journal")


def replacement_removable(claim, facts, replacement_empty):
    """A leftover goes only if it holds this claim's marker, or is provably empty."""
    leftover = facts.databases.get(REPLACEMENT)
    if leftover is None or leftover.comment == claim.marker:
        return True
    return leftover.comment is None and replacement_empty


def pristine(claim, facts, replacement_empty):
    extra = set(facts.databases) - DEFAULT_DATABASES
    if REPLACEMENT in extra:
        leftover = facts.databases[REPLACEMENT]
        if not (
            identifier_matches(claim, facts)
            and leftover.comment is None
            and replacement_empty
        ):
            return False
        extra.discard(REPLACEMENT)
    return not extra and not facts.roles and facts.defaults_clean


def classify_setup(claim, facts, journal, replacement_empty):
    """fresh, claimed or interrupted first creation; anything else refuses."""
    if journal is not None:
        raise Refusal("reset incomplete; run reset")
    if DATABASE in facts.databases:
        prove_main(claim, facts)
        return "claimed"
    if pristine(claim, facts, replacement_empty):
        return "fresh"
    leftover = facts.databases.get(REPLACEMENT)
    if (
        leftover is not None
        and leftover.comment == claim.marker
        and identifier_matches(claim, facts)
    ):
        return "interrupted"
    raise Refusal("cluster is not pristine")


def reset_action(claim, facts, journal, replacement_empty):
    """The next action of design D7's state table, or a refusal."""
    if not identifier_matches(claim, facts):
        raise Refusal("cluster identifier")
    phase = journal["phase"] if journal else None
    if DATABASE not in facts.databases:
        leftover = facts.databases.get(REPLACEMENT)
        if (
            phase == "replacing"
            and leftover is not None
            and leftover.comment == claim.marker
        ):
            return "rename"
        raise Refusal("target database")
    prove_main(claim, facts, allow_fence=phase is not None)
    if phase == "replaced":
        return "postcheck"
    if not replacement_removable(claim, facts, replacement_empty):
        raise Refusal("replacement database")
    if phase is None:
        return "start"
    if phase == "removing-files":
        return "remove"
    return "quiesce" if phase == "quiescing" else "redo"


def database_identifier(name):
    """The only way a destructive statement gets a name."""
    if name not in (DATABASE, REPLACEMENT):
        raise Refusal("database name")
    return sql.Identifier(name)


# ----- account state ----------------------------------------------------------------
@dataclass(frozen=True)
class AccountRecord:
    email_display: str
    display_name: str
    verified: bool
    disabled: bool
    credential_version: int
    memberships: tuple  # (organization id, organization name, role, revoked)
    credentials: tuple  # (kind, version, is argon2id)


def account_differences(owner, record):
    """Why an account no longer matches the inventory. Names only, never values."""
    differences = []
    if record.disabled:
        differences.append("disabled user")
    if record.email_display != owner.email:
        differences.append("changed address")
    if record.display_name != owner.name:
        differences.append("changed name")
    if len(record.memberships) != 1:
        differences.append("membership count")
    else:
        _, organization, role, revoked = record.memberships[0]
        if organization != owner.organization:
            differences.append("other organization")
        if role != "owner":
            differences.append("non-owner membership")
        if revoked:
            differences.append("revoked membership")
    if record.credential_version != 1:
        differences.append("user credential version")
    if record.credentials != (("password", 1, True),):
        differences.append("changed credential")
    return differences


def shared_organizations(records):
    seen, shared = set(), set()
    for record in records.values():
        for organization_id, *_ in record.memberships:
            if organization_id in seen:
                shared.add(organization_id)
            seen.add(organization_id)
    return bool(shared)


def password_verifies(password, stored_hash):
    """Compare two values already held. Never rehashes, stores or authenticates."""
    from pwdlib import PasswordHash
    from pwdlib.hashers.argon2 import Argon2Hasher

    hasher = PasswordHash(
        (Argon2Hasher(memory_cost=65536, time_cost=3, parallelism=4),)
    )
    try:
        return hasher.verify(password, stored_hash)
    except Exception:
        return False


def evaluate_accounts(records, passwords, lookup):
    """Each owner: absent, unverified or verified. Any modification refuses both."""
    problems, states = [], {}
    if shared_organizations(records):
        problems.append("shared organization")
    for owner in OWNERS:
        record = records.get(owner.alias)
        if record is None:
            states[owner.alias] = "absent"
            continue
        differences = account_differences(owner, record)
        if passwords is None:
            differences.append("password file missing")
        elif not differences:
            stored = lookup(owner.email.lower())
            if stored is None or not password_verifies(passwords[owner.alias], stored):
                differences.append("credential mismatch")
        if differences:
            problems.append(f"{owner.alias}: " + ", ".join(differences))
        states[owner.alias] = "verified" if record.verified else "unverified"
    if problems:
        raise Refusal("modified demo account (" + "; ".join(problems) + "); run reset")
    return states


# ----- read-only inspection (design D6, class A) ------------------------------------
class Inspector:
    def __init__(self, private):
        self.private = private

    def _password(self):
        return (self.private / "postgres-password").read_text().strip()

    def connect(self, database):
        connection = psycopg.connect(
            host=HOST,
            port=PORT,
            dbname=database,
            user="postgres",
            password=self._password(),
            autocommit=True,
            connect_timeout=5,
        )
        connection.execute("SET default_transaction_read_only=on")
        return connection

    def clean(self, database):
        with self.connect(database) as c:
            return not c.execute(
                "SELECT 1 FROM pg_namespace n WHERE nspname !~ '^pg_' "
                "AND nspname NOT IN ('information_schema','public') "
                "UNION ALL SELECT 1 FROM pg_class r "
                "JOIN pg_namespace n ON n.oid=r.relnamespace "
                "WHERE nspname !~ '^pg_' AND nspname<>'information_schema' "
                "AND relkind IN ('r','p','v','m','S','f') LIMIT 1"
            ).fetchone()

    def facts(self):
        with self.connect(MAINTENANCE) as c:
            identifier = c.execute(
                "SELECT system_identifier::text FROM pg_control_system()"
            ).fetchone()[0]
            databases = {
                name: DatabaseFact(comment, allow, limit)
                for name, allow, limit, comment in c.execute(
                    "SELECT datname,datallowconn,datconnlimit,"
                    "shobj_description(oid,'pg_database') FROM pg_database "
                    "WHERE NOT datistemplate"
                ).fetchall()
            }
            roles = frozenset(
                row[0]
                for row in c.execute(
                    "SELECT rolname FROM pg_roles WHERE rolname !~ '^pg_' "
                    "AND rolname<>'postgres'"
                ).fetchall()
            )
        clean = all(self.clean(name) for name in DEFAULT_DATABASES if name in databases)
        return Facts(identifier, databases, roles, clean)

    def replacement_empty(self, facts):
        if REPLACEMENT not in facts.databases:
            return True
        try:
            return self.clean(REPLACEMENT)
        except psycopg.Error:
            return False

    def has_schema(self):
        with self.connect(DATABASE) as c:
            return (
                c.execute("SELECT to_regclass('app.users')").fetchone()[0] is not None
            )

    def records(self):
        records = {}
        with self.connect(DATABASE) as c:
            for owner in OWNERS:
                user = c.execute(
                    "SELECT id,email_display,display_name,verified_at IS NOT NULL,"
                    "disabled_at IS NOT NULL,credential_version FROM app.users "
                    "WHERE email_key=%s",
                    (owner.email.lower(),),
                ).fetchone()
                if user is None:
                    continue
                memberships = c.execute(
                    "SELECT o.id,o.name,m.role,m.revoked_at IS NOT NULL "
                    "FROM app.memberships m "
                    "JOIN app.organizations o ON o.id=m.organization_id "
                    "WHERE m.user_id=%s ORDER BY o.id",
                    (user[0],),
                ).fetchall()
                credentials = c.execute(
                    "SELECT kind,version,COALESCE(password_hash LIKE '$argon2id$%%',"
                    "false) FROM app.user_credentials WHERE user_id=%s ORDER BY kind",
                    (user[0],),
                ).fetchall()
                records[owner.alias] = AccountRecord(
                    user[1],
                    user[2],
                    user[3],
                    user[4],
                    user[5],
                    tuple(tuple(m) for m in memberships),
                    tuple(tuple(x) for x in credentials),
                )
        return records

    def credential_lookup(self, target):
        """The restricted lookup intended for login, as the auth login, read-only."""

        def lookup(email):
            with manage.connection(target, "auth") as c:
                c.execute("SET TRANSACTION READ ONLY")
                c.execute("SET LOCAL ROLE xs_auth")
                row = c.execute(
                    "SELECT password_hash FROM app.credential_lookup(%s)", (email,)
                ).fetchone()
            return row[0] if row else None

        return lookup


def preflight(private, inspector=None):
    """Design D6 steps 4 and 5. Reads only: it is given no mutating operation."""
    inspector = inspector or Inspector(private)
    target = load_target(private)
    claim = read_claim(private)
    journal = read_journal(private)
    passwords = read_passwords(private)
    try:
        facts = inspector.facts()
        empty = inspector.replacement_empty(facts)
    except psycopg.Error:
        raise Refusal("target inspection") from None
    classification = classify_setup(claim, facts, journal, empty)
    states = {owner.alias: "absent" for owner in OWNERS}
    if classification == "claimed":
        try:
            if inspector.has_schema():
                states = evaluate_accounts(
                    inspector.records(),
                    passwords,
                    inspector.credential_lookup(target),
                )
        except psycopg.Error:
            raise Refusal("account inspection") from None
    return classification, states


# ----- mutation (design D6 class C and D7) ------------------------------------------
class Cluster:
    """Administrative connection, holding the advisory lock for one operation."""

    def __init__(self, private):
        self.private = private
        self.connection = None

    def __enter__(self):
        self.connection = psycopg.connect(
            host=HOST,
            port=PORT,
            dbname=MAINTENANCE,
            user="postgres",
            password=(self.private / "postgres-password").read_text().strip(),
            autocommit=True,
            connect_timeout=5,
        )
        if not self.connection.execute(
            "SELECT pg_try_advisory_lock(%s)", (ADVISORY_KEY,)
        ).fetchone()[0]:
            self.connection.close()
            raise Refusal("busy")
        return self

    def __exit__(self, *_):
        self.connection.close()

    def execute(self, statement, parameters=None):
        return self.connection.execute(statement, parameters)


def _observed(private):
    inspector = Inspector(private)
    facts = inspector.facts()
    return facts, inspector.replacement_empty(facts)


def create_replacement(cluster, claim, facts, empty, fault=None):
    """Step 7, and the first step of first creation. Connect rights stay revoked."""
    if not replacement_removable(claim, facts, empty):
        raise Refusal("replacement database")
    name = database_identifier(REPLACEMENT)
    if REPLACEMENT in facts.databases:
        cluster.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(name))
    if fault:
        fault("before-create")
    cluster.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(name))
    if fault:
        fault("after-create")
    cluster.execute(
        sql.SQL("COMMENT ON DATABASE {} IS {}").format(name, sql.Literal(claim.marker))
    )
    if fault:
        fault("after-marker")
    cluster.execute(sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(name))
    if fault:
        fault("after-revoke")


def rename_replacement(cluster, claim, facts):
    """Step 9. No login may connect until guarded initialization has succeeded."""
    leftover = facts.databases.get(REPLACEMENT)
    if DATABASE in facts.databases or not leftover or leftover.comment != claim.marker:
        raise Refusal("replacement database")
    name = database_identifier(REPLACEMENT)
    cluster.execute(sql.SQL("REVOKE CONNECT ON DATABASE {} FROM PUBLIC").format(name))
    cluster.execute(
        sql.SQL("ALTER DATABASE {} RENAME TO {}").format(
            name, database_identifier(DATABASE)
        )
    )


def guarded_initialize(target, fault=None):
    """Existing bootstrap and migrations, with connect rights for migrators only.

    Bootstrap grants CONNECT to the logins it is given, so runtime logins get theirs in
    a final transaction, only after every history has reached head.
    """
    admin_url = manage.admin_url(target)
    migrators = Target(
        target.host,
        target.port,
        target.database,
        {purpose: target.credentials[purpose] for purpose in MIGRATORS},
    )
    bootstrap(migrators, admin_url)
    with initialization_authority(migrators, admin_url):
        for history in ("app", "workflow", "evaluation"):
            migrate(migrators, history, "head", initialize=True)
            if fault:
                fault("after-migrate-" + history)
    if fault:
        fault("before-runtime-grant")
    bootstrap(target, admin_url)


def _refuse_prepared_transaction(cluster):
    if cluster.execute(
        "SELECT count(*) FROM pg_prepared_xacts WHERE database=%s", (DATABASE,)
    ).fetchone()[0]:
        raise Refusal("prepared transaction")


def _end_sessions(cluster, keep=None):
    """End every session on the demo database except a held one, and prove it."""
    deadline = time.monotonic() + FENCE_WAIT_SECONDS
    while True:
        cluster.execute(
            "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            "WHERE datname=%s AND pid IS DISTINCT FROM %s",
            (DATABASE, keep),
        )
        if not cluster.execute(
            "SELECT count(*) FROM pg_stat_activity "
            "WHERE datname=%s AND pid IS DISTINCT FROM %s",
            (DATABASE, keep),
        ).fetchone()[0]:
            return
        if time.monotonic() > deadline:
            raise Refusal("sessions remain")
        time.sleep(0.2)


def fence(cluster):
    """Fence only, for a database whose accounts were counted or are already gone."""
    name = database_identifier(DATABASE)
    cluster.execute(sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS false").format(name))
    _refuse_prepared_transaction(cluster)
    _end_sessions(cluster)


def count_unrelated(connection):
    """Accounts outside the inventory, on a connection the caller already holds."""
    if connection.execute("SELECT to_regclass('app.users')").fetchone()[0] is None:
        return 0
    return connection.execute(
        "SELECT count(*) FROM app.users WHERE email_key <> ALL(%s)",
        ([owner.email.lower() for owner in OWNERS],),
    ).fetchone()[0]


def fence_and_count(cluster, inspector, fault=None, capture=None):
    """Step 4. Exclude every writer, then count what the replacement will remove.

    A fenced database accepts no connection, so one read-only connection opens first.
    `CONNECTION LIMIT 0` admits only a superuser while it opens, including on a rerun
    that must briefly reopen an already fenced database. The count runs only after new
    connections are denied and every other session has ended, so nothing can change it.
    """
    name = database_identifier(DATABASE)
    cluster.execute(sql.SQL("ALTER DATABASE {} CONNECTION LIMIT 0").format(name))
    if fault:
        fault("after-limit")
    cluster.execute(sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS true").format(name))
    with inspector.connect(DATABASE) as held:
        if fault:
            fault("after-hold")
        cluster.execute(
            sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS false").format(name)
        )
        if fault:
            fault("after-fence")
        _refuse_prepared_transaction(cluster)
        keep = held.execute("SELECT pg_backend_pid()").fetchone()[0]
        _end_sessions(cluster, keep)
        count = count_unrelated(held)
        if capture:
            capture(held)
    _end_sessions(cluster)
    return count


def lift_fence(cluster):
    """Restore connections, limit first. The journal stays until a release finishes."""
    name = database_identifier(DATABASE)
    cluster.execute(sql.SQL("ALTER DATABASE {} CONNECTION LIMIT -1").format(name))
    cluster.execute(sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS true").format(name))


def drop_main(cluster):
    cluster.execute(
        sql.SQL("DROP DATABASE {} WITH (FORCE)").format(database_identifier(DATABASE))
    )


def provision(private, fault=None):
    """Setup's mutations, after preflight passed. It classifies again before writing."""
    claim, target = read_claim(private), load_target(private)
    journal, passwords = read_journal(private), read_passwords(private)
    facts, empty = _observed(private)
    classification = classify_setup(claim, facts, journal, empty)
    with Cluster(private) as cluster:
        if classification == "fresh":
            claim = record_cluster(private, claim, facts.cluster_identifier)
            create_replacement(cluster, claim, facts, empty, fault)
            facts, empty = _observed(private)
        if classification in ("fresh", "interrupted"):
            rename_replacement(cluster, claim, facts)
        guarded_initialize(target, fault)
    if passwords is None:
        generate_passwords(private)
    print("Target ready: " + classification)


def reset_context(private):
    load_target(private)  # Target identity is proved first, before any connection.
    return read_claim(private), read_journal(private), *_observed(private)


def _confirmed(value):
    if value != DATABASE:
        raise Refusal("reset confirmation")


def reset_step(private, step, *, services=(), fault=None):
    """One step of design D7. The wrapper runs them in order, with checks between."""
    claim, journal, facts, empty = reset_context(private)
    action = reset_action(claim, facts, journal, empty)
    if step == "check":
        print(action)
        return
    if step == "services":
        print(" ".join(journal["services"]) if journal else "")
        return
    if step == "begin":
        if journal is None:
            # Writers still run here, so the count waits for the fence.
            write_journal(private, "quiescing", sorted(set(services)), None)
        return
    if journal is None:
        raise Refusal("reset journal")
    with Cluster(private) as cluster:
        if step == "fence":
            if action == "quiesce":

                def capture(held):
                    attempts = []
                    if held.execute(
                        "SELECT to_regclass('app.intake_attempts')"
                    ).fetchone()[0]:
                        attempts = [
                            str(row[0])
                            for row in held.execute(
                                "SELECT id FROM app.intake_attempts"
                            ).fetchall()
                        ]
                    _replace_private(
                        private / "evidence-attempts.json",
                        {"token": claim.token, "attempts": attempts},
                    )

                count = fence_and_count(cluster, Inspector(private), fault, capture)
                write_journal(private, "quiescing", journal["services"], count)
            elif action in ("redo", "remove"):
                # The original has been fenced since it was counted, and may already
                # be gone, so the empty replacement must not overwrite that count.
                fence(cluster)
            else:
                raise Refusal("reset order")
        elif step == "lift":
            if action != "quiesce":
                raise Refusal("reset order")
            lift_fence(cluster)
        elif step == "mark-removing":
            if action not in ("quiesce", "remove"):
                raise Refusal("reset order")
            if (
                facts.databases[DATABASE].allow_connections
                or journal["unrelated_accounts"] is None
            ):
                raise Refusal("reset fence")
            evidence = private / "evidence-reset.json"
            if evidence.is_symlink() or not evidence.is_file():
                raise Refusal("evidence inventory")
            write_journal(
                private,
                "removing-files",
                journal["services"],
                journal["unrelated_accounts"],
            )
        elif step == "mark-replacing":
            if action not in ("quiesce", "redo", "remove"):
                raise Refusal("reset order")
            if facts.databases[DATABASE].allow_connections:
                raise Refusal("reset fence")
            if journal["unrelated_accounts"] is None:
                raise Refusal("reset journal")
            write_journal(
                private,
                "replacing",
                journal["services"],
                journal["unrelated_accounts"],
            )
        elif step == "create":
            if action != "redo":
                raise Refusal("reset order")
            create_replacement(cluster, claim, facts, empty, fault)
        elif step == "drop":
            leftover = facts.databases.get(REPLACEMENT)
            if action != "redo" or not leftover or leftover.comment != claim.marker:
                raise Refusal("reset order")
            if facts.databases[DATABASE].allow_connections:
                raise Refusal("reset fence")
            drop_main(cluster)
        elif step == "rename":
            if action != "rename":
                raise Refusal("reset order")
            rename_replacement(cluster, claim, facts)
        elif step == "mark-replaced":
            if action != "redo":
                raise Refusal("reset order")
            write_journal(
                private,
                "replaced",
                journal["services"],
                journal["unrelated_accounts"],
            )
        else:
            raise Refusal("reset step")


def reset_initialize(private, fault=None):
    """Step 11. Needs the journal at `replaced`, after the post-check passed."""
    claim, journal, facts, empty = reset_context(private)
    if reset_action(claim, facts, journal, empty) != "postcheck":
        raise Refusal("reset order")
    with Cluster(private):
        guarded_initialize(load_target(private), fault)


def reset_finish(private):
    """Delete the journal: only now is the reset, or its release, complete."""
    claim, journal, facts, empty = reset_context(private)
    if journal is None:
        raise Refusal("reset journal")
    action = reset_action(claim, facts, journal, empty)
    main = facts.databases.get(DATABASE)
    if action == "quiesce" and (
        not main.allow_connections or main.connection_limit != -1
    ):
        raise Refusal("reset fence")
    if action not in ("quiesce", "postcheck"):
        raise Refusal("reset order")
    for name in ("evidence-reset.json", "evidence-attempts.json"):
        inventory = private / name
        if inventory.exists():
            inventory.unlink()
    (private / JOURNAL).unlink()
    if action == "postcheck":
        print(
            f"Removed {journal['unrelated_accounts']} accounts "
            "outside the demo inventory."
        )


# ----- onboarding through the public routes (design D3) -----------------------------
class AccountFailure(Exception):
    """An owner could not advance. The message holds no secret."""


class Http:
    def request(self, method, url, headers=None, body=None):
        request = urllib.request.Request(
            url, data=body, headers=headers or {}, method=method
        )
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                return response.status, dict(response.headers), response.read()
        except urllib.error.HTTPError as error:
            return error.code, dict(error.headers), error.read()
        except OSError:
            raise AccountFailure("service unavailable") from None


class Onboarding:
    def __init__(
        self,
        http,
        origin,
        *,
        api="http://api:8000",
        mail="http://mailpit:8025",
        sleep=time.sleep,
        wait=MAIL_WAIT_SECONDS,
    ):
        self.http, self.origin, self.api, self.mail = http, origin, api, mail
        self.sleep, self.wait = sleep, wait

    def _bootstrap(self):
        status, headers, body = self.http.request(
            "GET", self.api + "/api/v1/auth/csrf", {"Origin": self.origin}
        )
        if status != 200:
            raise AccountFailure("CSRF bootstrap refused")
        cookie = next(
            (
                value.split(";", 1)[0]
                for name, value in headers.items()
                if name.lower() == "set-cookie"
            ),
            None,
        )
        if cookie is None:
            raise AccountFailure("CSRF bootstrap refused")
        return {
            "Origin": self.origin,
            "Cookie": cookie,
            "X-CSRF-Token": json.loads(body)["csrf_token"],
            "Content-Type": "application/json",
        }

    def _post(self, path, headers, payload):
        return self.http.request(
            "POST", self.api + path, headers, json.dumps(payload).encode()
        )[0]

    def register(self, owner, password):
        status = self._post(
            "/api/v1/auth/register",
            self._bootstrap(),
            {
                "name": owner.name,
                "organization_name": owner.organization,
                "email": owner.email,
                "password": password,
            },
        )
        if status == 422:
            raise AccountFailure("registration rejected by policy")
        if status != 202:
            raise AccountFailure("registration refused")

    def _messages(self, owner):
        try:
            status, _, body = self.http.request(
                "GET", self.mail + "/api/v1/messages?limit=200"
            )
        except AccountFailure:
            raise AccountFailure("local inbox unavailable") from None
        if status != 200:
            raise AccountFailure("local inbox unavailable")
        return [
            message["ID"]
            for message in json.loads(body)["messages"]
            if any(to.get("Address") == owner.email for to in message.get("To", []))
        ]

    def verify(self, owner):
        before = set(self._messages(owner))
        headers = self._bootstrap()
        status = self._post(
            "/api/v1/auth/verification/request", headers, {"email": owner.email}
        )
        if status != 202:
            raise AccountFailure("verification request refused")
        waited = 0.0
        while True:
            new = [m for m in self._messages(owner) if m not in before]
            if new:
                break
            if waited >= self.wait:
                raise AccountFailure(
                    "no new verification message; retry after about 60 seconds "
                    "(hourly limits may require a longer wait or reset)"
                )
            self.sleep(0.5)
            waited += 0.5
        status, _, body = self.http.request(
            "GET", self.mail + "/api/v1/message/" + new[0]
        )
        found = (
            MAIL_TOKEN.search(json.loads(body).get("Text", ""))
            if status == 200
            else None
        )
        if not found:
            raise AccountFailure("verification message unreadable")
        status = self._post(
            "/api/v1/auth/verification/confirm", headers, {"token": found.group(1)}
        )
        if status != 200:
            raise AccountFailure("verification token rejected")


def advance_owners(onboarding, passwords, states):
    """Register and verify as each state requires. Returns failures by alias."""
    failures = {}
    for owner in OWNERS:
        try:
            if states[owner.alias] == "absent":
                onboarding.register(owner, passwords[owner.alias])
            if states[owner.alias] != "verified":
                onboarding.verify(owner)
        except AccountFailure as failure:
            failures[owner.alias] = str(failure)
    return failures


def accounts(private, origin, http=None):
    classification, states = preflight(private)
    if classification != "claimed":
        raise Refusal("target not provisioned")
    passwords = read_passwords(private)
    if passwords is None:
        raise Refusal("password file")
    with Cluster(private):
        failures = advance_owners(Onboarding(http or Http(), origin), passwords, states)
    _, final = preflight(private)
    for owner in OWNERS:
        state = final[owner.alias]
        reason = failures.get(owner.alias)
        print(f"{owner.alias}: {state}" + (f" ({reason})" if reason else ""))
    if any(final[owner.alias] != "verified" for owner in OWNERS):
        raise Refusal("demo owner not verified")


def status(private):
    classification, states = preflight(private)
    print("Target: " + classification)
    for owner in OWNERS:
        print(
            f"{owner.alias}: {states[owner.alias]}; {owner.email}; {owner.organization}"
        )
    print(PREPARED_NOTICE)


def run(operation, private, *, confirm=None, services=(), origin=None):
    """Dispatch from `localdev.manage`. There is no fault option here, by design."""
    reset_steps = {
        "demo-reset-check": "check",
        "demo-reset-services": "services",
        "demo-reset-begin": "begin",
        "demo-reset-fence": "fence",
        "demo-reset-lift": "lift",
        "demo-reset-mark-replacing": "mark-replacing",
        "demo-reset-mark-removing": "mark-removing",
        "demo-reset-create": "create",
        "demo-reset-drop": "drop",
        "demo-reset-rename": "rename",
        "demo-reset-mark-replaced": "mark-replaced",
    }
    if operation == "demo-bootstrap":
        bootstrap_private(private)
    elif operation == "demo-preflight":
        classification, states = preflight(private)
        print("Preflight passed: " + classification)
        for alias, state in states.items():
            print(f"{alias}: {state}")
    elif operation == "demo-provision":
        provision(private)
    elif operation == "demo-accounts":
        accounts(private, origin)
    elif operation == "demo-status":
        status(private)
    elif operation in reset_steps:
        _confirmed(confirm)
        reset_step(private, reset_steps[operation], services=services)
    elif operation == "demo-reset-initialize":
        _confirmed(confirm)
        reset_initialize(private)
    elif operation == "demo-reset-finish":
        _confirmed(confirm)
        reset_finish(private)
    else:
        raise Refusal("unknown operation")


def main(operation, *, confirm=None, services=(), origin=None):
    try:
        run(
            operation,
            Path(private_dir()),
            confirm=confirm,
            services=services,
            origin=origin,
        )
    except Refusal as refusal:
        print(f"Refused: {refusal}", file=sys.stderr)
        return 3
    except psycopg.Error as error:
        # Driver errors can hold connection details, so only the type is printed.
        print(
            f"Refused: database step failed ({type(error).__name__})", file=sys.stderr
        )
        return 3
    return 0
