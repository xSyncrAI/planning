"""Privileged bootstrap is separate from ordinary Alembic upgrades."""

from contextlib import contextmanager

import psycopg
from psycopg import sql

from database.settings import CAPABILITIES, OWNERS

NONLOGIN = (
    "xs_app_owner",
    "xs_workflow_owner",
    "xs_eval_owner",
    "xs_gate",
    "xs_eval_publisher",
    *(f"xs_{p}" for p in CAPABILITIES),
)


def role_edges(target):
    edges = {
        "xs_app_owner": {"xs_gate": (True, True, False)},
        "xs_evaluator": {"xs_eval_publisher": (False, True, False)},
    }
    for p, cred in target.credentials.items():
        parents = [OWNERS[p]] if p in OWNERS else [f"xs_{p}"]
        if p == "app_migration":
            parents += ["xs_gate"]
        edges[cred["username"]] = {r: (False, True, False) for r in parents}
    return edges


def admin_connection(target, admin_url):
    if not admin_url:
        raise ValueError("SYNCRAI_DB_ADMIN_URL is required for explicit bootstrap")
    c = psycopg.connect(admin_url, autocommit=True)
    if (c.info.dbname, c.info.host, c.info.port) != (
        target.database,
        target.host,
        target.port,
    ):
        c.close()
        raise ValueError("Administrative connection does not match the selected target")
    return c


def bootstrap(target, admin_url):
    """Reject privilege drift before mutation; never reset an existing password."""
    edges = role_edges(target)
    desired = {r: False for r in NONLOGIN} | {
        c["username"]: True for c in target.credentials.values()
    }
    with admin_connection(target, admin_url) as conn, conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(55150060)")
        for name, login in desired.items():
            row = conn.execute(
                "SELECT "
                "rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolinherit,rolrepl"
                "ication,rolbypassrls FROM pg_roles WHERE rolname=%s",
                (name,),
            ).fetchone()
            if row and tuple(row) != (login, False, False, False, False, False, False):
                raise ValueError("Existing database role has incompatible attributes")
            memberships = conn.execute(
                "SELECT "
                "parent.rolname,m.inherit_option,m.set_option,m.admin_option FROM "
                "pg_auth_members m JOIN pg_roles parent ON parent.oid=m.roleid "
                "JOIN pg_roles child ON child.oid=m.member WHERE child.rolname=%s",
                (name,),
            ).fetchall()
            existing = {r[0]: tuple(r[1:]) for r in memberships}
            if (
                row
                and existing != edges.get(name, {})
                and not (name == "xs_evaluator" and existing == {})
            ):
                raise ValueError("Existing database role has incompatible memberships")
        for name, login in desired.items():
            if conn.execute(
                "SELECT 1 FROM pg_roles WHERE rolname=%s", (name,)
            ).fetchone():
                continue
            if login:
                password = next(
                    c["password"]
                    for c in target.credentials.values()
                    if c["username"] == name
                )
                conn.execute(
                    sql.SQL(
                        "CREATE ROLE {} LOGIN NOINHERIT NOSUPERUSER NOCREATEDB "
                        "NOCREATEROLE NOREPLICATION NOBYPASSRLS PASSWORD {}"
                    ).format(sql.Identifier(name), sql.Literal(password))
                )
            else:
                conn.execute(
                    sql.SQL(
                        "CREATE ROLE {} NOLOGIN NOINHERIT NOSUPERUSER NOCREATEDB "
                        "NOCREATEROLE NOREPLICATION NOBYPASSRLS"
                    ).format(sql.Identifier(name))
                )
        for child, parents in edges.items():
            for parent, (inherit, set_role, admin) in parents.items():
                conn.execute(
                    sql.SQL("GRANT {} TO {} WITH INHERIT {}, SET {}, ADMIN {}").format(
                        sql.Identifier(parent),
                        sql.Identifier(child),
                        sql.SQL(str(inherit).upper()),
                        sql.SQL(str(set_role).upper()),
                        sql.SQL(str(admin).upper()),
                    )
                )
        db = sql.Identifier(target.database)
        conn.execute(
            sql.SQL("REVOKE CONNECT,CREATE ON DATABASE {} FROM PUBLIC").format(db)
        )
        conn.execute("REVOKE CREATE ON SCHEMA public FROM PUBLIC")
        for c in target.credentials.values():
            conn.execute(
                sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                    db, sql.Identifier(c["username"])
                )
            )
        for owner, _schema in [
            ("xs_app_owner", "app"),
            ("xs_gate", "app"),
            ("xs_workflow_owner", "workflow"),
            ("xs_eval_owner", "evaluation"),
        ]:
            conn.execute(
                sql.SQL(
                    "ALTER DEFAULT PRIVILEGES FOR ROLE {} REVOKE EXECUTE ON FUNCTIONS "
                    "FROM PUBLIC"
                ).format(sql.Identifier(owner))
            )


@contextmanager
def initialization_authority(target, admin_url):
    """Temporary database CREATE, never available to runtime login roles."""
    owners = tuple(OWNERS.values())
    with admin_connection(target, admin_url) as conn:
        try:
            for owner in owners:
                conn.execute(
                    sql.SQL("GRANT CREATE ON DATABASE {} TO {}").format(
                        sql.Identifier(target.database), sql.Identifier(owner)
                    )
                )
            yield
        finally:
            for owner in owners:
                conn.execute(
                    sql.SQL("REVOKE CREATE ON DATABASE {} FROM {}").format(
                        sql.Identifier(target.database), sql.Identifier(owner)
                    )
                )
