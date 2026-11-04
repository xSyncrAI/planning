"""Disposable-database evidence for evaluator-only storage (xSyncrAI-019, design D6).

Creates its own disposable PostgreSQL (never a caller target), installs every
history, loads disposable sealed-dataset and label rows as the evaluator, and proves:
- the evaluator holds exactly the eval_0001 SELECT/INSERT grants (no broadening);
- the evaluator login cannot read evaluation tables without SET ROLE;
- every runtime login, with and without its capability role, and the app/workflow
  migrators are denied;
- no app or workflow view, function or rule depends on the evaluation schema.

Run: backend/.venv/bin/python -m database.verify_evaluation   (requires Docker)
"""

import datetime
import hashlib
import json
import secrets
import uuid

from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from database.cluster import DisposableCluster
from database.evaluation_store import insert_labels, register_sealed_dataset
from database.manage import initialize

RUNTIME = ("app", "auth", "client", "sync", "workflow")
MIGRATORS = (
    ("app_migration", "xs_app_owner"),
    ("workflow_migration", "xs_workflow_owner"),
)
TABLES = (
    "evaluation.sealed_datasets",
    "evaluation.labels",
    "evaluation.alembic_version",
)
CHECKS = []


def passed(label):
    CHECKS.append(label)
    print(f"PASS {label}")


def denied(connection, statement):
    try:
        with connection.begin_nested():
            connection.exec_driver_sql(statement)
    except DBAPIError as error:
        assert error.orig.sqlstate == "42501", error.orig.sqlstate
        return True
    raise AssertionError(f"not denied: {statement}")


def run():
    cluster = DisposableCluster()
    try:
        cluster.start()
        target = cluster.target
        initialize(target, cluster.admin_url())
        passed("disposable cluster initialized through non-superuser migration logins")

        evaluator = create_engine(target.url("evaluator"), hide_parameters=True)
        with evaluator.begin() as c:
            for table in TABLES[:2]:
                denied(c, f"SELECT * FROM {table}")
        passed(
            "evaluator login without SET ROLE is denied evaluation tables "
            "(INHERIT FALSE)"
        )

        with cluster.admin() as admin:
            privileges = admin.execute(
                "SELECT table_name, "
                "string_agg(privilege_type, ',' ORDER BY privilege_type) "
                "FROM information_schema.role_table_grants "
                "WHERE grantee='xs_evaluator' AND table_schema='evaluation' "
                "GROUP BY table_name ORDER BY table_name"
            ).fetchall()
        # Pinned exactly as eval_0001 installs them. The alembic_version grant is
        # pre-existing 006 state (GRANT ... ON ALL TABLES runs after Alembic creates
        # its version table); 019 neither adds nor uses it.
        assert [tuple(r) for r in privileges] == [
            ("alembic_version", "INSERT,SELECT"),
            ("labels", "INSERT,SELECT"),
            ("sealed_datasets", "INSERT,SELECT"),
        ], privileges
        passed(
            "xs_evaluator holds exactly the eval_0001 SELECT/INSERT grants; nothing "
            "was broadened (finding: includes pre-existing evaluation.alembic_version)"
        )

        disposable_seed = secrets.token_bytes(32)
        case_refs = [uuid.uuid4() for _ in range(3)]
        with evaluator.begin() as c:
            dataset = register_sealed_dataset(
                c,
                version="v0.1-heldout-disposable",
                manifest={"disposable": True, "cases": 3},
                seed_digest=hashlib.sha256(disposable_seed).digest(),
                frozen_at=datetime.datetime.now(datetime.UTC),
            )
            assert (
                insert_labels(
                    c,
                    dataset,
                    {ref: {"disposable": i} for i, ref in enumerate(case_refs)},
                )
                == 3
            )
        with evaluator.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_evaluator")
            assert c.scalar(text("SELECT count(*) FROM evaluation.labels")) == 3
            stored = c.scalar(
                text("SELECT seed_digest FROM evaluation.sealed_datasets")
            )
            assert bytes(stored) != disposable_seed and len(bytes(stored)) == 32
            for statement in (
                "UPDATE evaluation.labels SET expected='{}'",
                "DELETE FROM evaluation.labels",
                "TRUNCATE evaluation.labels",
            ):
                denied(c, statement)
        passed(
            "disposable dataset and labels inserted as the evaluator; seed digest "
            "stored, never the seed; UPDATE/DELETE/TRUNCATE denied"
        )

        for purpose in RUNTIME:
            engine = create_engine(target.url(purpose), hide_parameters=True)
            try:
                with engine.begin() as c:
                    for table in TABLES:
                        denied(c, f"SELECT * FROM {table}")
                    c.exec_driver_sql(f"SET LOCAL ROLE xs_{purpose}")
                    for table in TABLES:
                        denied(c, f"SELECT * FROM {table}")
                    denied(c, "SET LOCAL ROLE xs_evaluator")
            finally:
                engine.dispose()
            passed(
                f"{purpose}: login and capability role denied every evaluation "
                "table and xs_evaluator"
            )
        for purpose, owner in MIGRATORS:
            engine = create_engine(target.url(purpose), hide_parameters=True)
            try:
                with engine.begin() as c:
                    c.exec_driver_sql(f"SET LOCAL ROLE {owner}")
                    for table in TABLES:
                        denied(c, f"SELECT * FROM {table}")
            finally:
                engine.dispose()
            passed(f"{purpose}: migrator denied every evaluation table")

        with cluster.admin() as admin:
            dependents = admin.execute(
                "SELECT DISTINCT n.nspname, c.relname FROM pg_depend d "
                "JOIN pg_rewrite r ON r.oid=d.objid "
                "JOIN pg_class c ON c.oid=r.ev_class "
                "JOIN pg_namespace n ON n.oid=c.relnamespace "
                "JOIN pg_class t ON t.oid=d.refobjid "
                "JOIN pg_namespace tn ON tn.oid=t.relnamespace "
                "WHERE tn.nspname='evaluation' AND n.nspname IN ('app','workflow')"
            ).fetchall()
            functions = admin.execute(
                "SELECT n.nspname, p.proname FROM pg_proc p "
                "JOIN pg_namespace n ON n.oid=p.pronamespace "
                "WHERE n.nspname IN ('app','workflow') "
                "AND p.prosrc ILIKE '%evaluation.%'"
            ).fetchall()
        assert dependents == [] and functions == [], (dependents, functions)
        passed(
            "no app or workflow view, rule or function depends on the evaluation schema"
        )
        evaluator.dispose()
        print(json.dumps({"checks_passed": len(CHECKS), "postgres": "18.6"}))
    finally:
        cluster.close()


if __name__ == "__main__":
    run()
