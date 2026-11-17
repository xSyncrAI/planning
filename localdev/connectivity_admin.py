"""One-shot checks inside the smoke harness administrative container."""

import json
import sys

import psycopg
from alembic.script import ScriptDirectory
from database.manage import HISTORIES, configuration, initialize

from localdev.manage import admin_url, connection, target

SCHEMAS = {"app": "app", "workflow": "workflow", "evaluation": "evaluation"}


class MigrationMismatch(Exception):
    """A reachable history is not at the checkout's heads."""


def heads():
    t = target()
    result = {}
    for history, (_, purpose) in HISTORIES.items():
        expected = set(
            ScriptDirectory.from_config(configuration(t, history)).get_heads()
        )
        schema = SCHEMAS[history]
        owner = {
            "app": "xs_app_owner",
            "workflow": "xs_workflow_owner",
            "evaluation": "xs_eval_owner",
        }[history]
        with connection(t, purpose) as conn:
            conn.execute("SET LOCAL statement_timeout='5s'")
            conn.execute(f"SET LOCAL ROLE {owner}")
            found = conn.execute(
                "SELECT to_regclass(%s)", (schema + ".alembic_version",)
            ).fetchone()[0]
            actual = (
                set()
                if found is None
                else {
                    r[0]
                    for r in conn.execute(
                        f"SELECT version_num FROM {schema}.alembic_version"
                    )
                }
            )
        result[history] = dict(expected=sorted(expected), actual=sorted(actual))
    if any(v["expected"] != v["actual"] for v in result.values()):
        raise MigrationMismatch()
    return result


def database():
    t = target()
    for purpose, table in [("app", "app.organizations"), ("workflow", "workflow.jobs")]:
        with connection(t, purpose) as conn:
            conn.execute("SET LOCAL statement_timeout='5s'")
            conn.execute(f"SET LOCAL ROLE xs_{purpose}")
            conn.execute(f"SELECT count(*) FROM {table}").fetchone()
            assert not conn.execute(
                "SELECT rolsuper OR rolcreatedb OR rolcreaterole "
                "FROM pg_roles WHERE rolname=session_user"
            ).fetchone()[0]
            for owner in ("xs_app_owner", "xs_workflow_owner", "xs_eval_owner"):
                assert not conn.execute(
                    "SELECT pg_has_role(session_user,%s,'MEMBER')", (owner,)
                ).fetchone()[0]
        for forbidden in {"app", "workflow", "evaluation"} - {purpose}:
            with connection(t, purpose) as conn:
                conn.execute("SET LOCAL statement_timeout='5s'")
                conn.execute(f"SET LOCAL ROLE xs_{purpose}")
                try:
                    conn.execute(f"SELECT * FROM {forbidden}.alembic_version")
                except psycopg.errors.InsufficientPrivilege:
                    pass
                else:
                    raise AssertionError("Cross-schema access")


def main(operation):
    try:
        if operation == "partial":
            t = target()
            initialize(t, admin_url(t), revisions={"app": "base"})
            value = {}
        elif operation == "heads":
            value = heads()
        elif operation == "database":
            database()
            value = {}
        else:
            raise ValueError("Unknown operation")
        print(json.dumps(dict(result="ok", details=value)))
        return 0
    except MigrationMismatch:
        print('{"result":"migration_mismatch"}')
        return 3
    except psycopg.OperationalError as exc:
        # No SQLSTATE means transport failure. Authentication and SQL errors are
        # deliberately not accepted as an expected stopped-database result.
        if exc.sqlstate is None:
            print('{"result":"database_unavailable"}')
            return 4
        print('{"result":"unexpected_error"}')
        return 1
    except Exception:
        print('{"result":"unexpected_error"}')
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
