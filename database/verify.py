"""End-to-end verification creates its own disposable clusters, never a target URL."""

import importlib.util
import json
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from unittest.mock import patch
from uuid import UUID

from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DBAPIError

from database.catalog import compare
from database.cluster import DisposableCluster
from database.manage import ROOT, configuration
from database.manage import initialize as initialize_current
from database.manage import migrate as migrate_current
from database.provision import bootstrap


def initialize(target, admin_url):
    return initialize_current(
        target, admin_url, revisions={"app": "app_0002", "workflow": "wf_0001"}
    )


def migrate(target, history, revision="head", **kwargs):
    if history == "app" and revision == "head":
        revision = "app_0002"
    return migrate_current(target, history, revision, **kwargs)


CHECKS = []


def passed(label):
    CHECKS.append(label)
    print("PASS:", label, flush=True)


def assert_error(conn, statement, state="42501", parameters=None):
    try:
        with conn.begin_nested():
            conn.execute(text(statement), parameters or {})
    except DBAPIError as exc:
        assert exc.orig.sqlstate == state, (state, exc.orig.sqlstate)
    else:
        raise AssertionError("Forbidden operation succeeded")


def q(n):
    return "'" + str(UUID(int=20000 + n)) + "'"


def helper(folder, name):
    spec = importlib.util.spec_from_file_location(
        name, ROOT / folder / "src/database.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def reference_checks(reference, migrated):
    with reference.admin() as c:
        for p in sorted((ROOT / "docs/architecture/ddl").glob("00*.sql")):
            c.execute(p.read_text())
    with reference.admin() as a, migrated.admin() as b:
        diff = compare(a, b)
        if diff:
            # Catalog definitions contain no secret data; make drift reviewable.
            raise AssertionError(json.dumps(diff, indent=2))
        assert (
            b.execute(
                (
                    "SELECT count(*) FROM pg_tables WHERE schemaname "
                    "IN ('app','workflow','evaluation')"
                )
            ).fetchone()[0]
            == 54
        )
    passed("51 reviewed tables plus 3 independent revision tables; full catalog parity")
    source = (ROOT / "docs/architecture/ddl/verify.sql").read_text()
    source = source.replace(
        "AND t.relkind='r'", "AND t.relkind='r' AND t.relname<>'alembic_version'"
    )
    r = subprocess.run(
        [
            "docker",
            "exec",
            "-i",
            migrated.container_id,
            "psql",
            "-U",
            "postgres",
            "-d",
            "xs006",
            "-v",
            "ON_ERROR_STOP=1",
        ],
        input=source,
        text=True,
        capture_output=True,
        check=False,
    )
    if r.returncode:
        raise AssertionError(r.stderr)
    assert r.stderr.count("PASS:") == 75
    passed("005 rollback suite: 75 checks against migrated definitions")
    # 005 concurrency suite deliberately accepts only its disposable name prefix.
    # Run its unchanged code with only the reviewed harness provenance adapter:
    # existing harness-owned container ID replaces the legacy prefix check, and
    # its fixed default database becomes this cluster's explicitly named xs006.
    script = (ROOT / "docs/architecture/ddl/verify-concurrency.py").read_text()
    script = script.replace(
        "if not container.startswith('xsyncrai-005-verify-'):",
        f"if container != {migrated.container_id!r}:",
    )
    script = script.replace("'postgres', '-qAt'", "'xs006', '-qAt'")
    script = script.replace('"postgres",\n    "-qAt"', '"xs006",\n    "-qAt"')
    migrated.inspect()
    r = subprocess.run(
        [sys.executable, "-c", script, migrated.container_id],
        capture_output=True,
        text=True,
        check=False,
    )
    if r.returncode:
        raise AssertionError(r.stderr)
    assert r.stdout.count("PASS:") == 5
    passed("005 concurrency suite: 5 checks with target/provenance adapter only")


def lifecycle(cluster, temp):
    target = cluster.target
    cfg = configuration(target, "app")
    ordinary = configuration(target, "app")
    ordinary.attributes["disposable_token"] = None
    try:
        command.downgrade(ordinary, "base")
    except ValueError:
        pass
    else:
        raise AssertionError("Ordinary target downgrade not rejected")
    passed("baseline downgrade refuses missing disposable provenance")
    with cluster.admin() as c:
        other_heads = c.execute(
            (
                "SELECT version_num FROM "
                "workflow.alembic_version UNION ALL SELECT "
                "version_num FROM evaluation.alembic_version "
                "ORDER BY 1"
            )
        ).fetchall()
    with cluster.admin() as c:
        c.execute(
            "INSERT INTO app.case_decisions(id,organization_id,case_id,actor_id,"
            "kind,authority_basis,rationale,expected_version,idempotency_key,"
            "payload_fingerprint) SELECT gen_random_uuid(),organization_id,id,"
            "'00000000-0000-0000-0000-000000002329'::uuid,'request_more',"
            "'synthetic reviewer','Preserve this review record',version,"
            "'forward-upgrade',repeat('a',64) FROM app.cases "
            "WHERE id='00000000-0000-0000-0000-000000002335'::uuid"
        )
    command.downgrade(cfg, "app_0001")
    with cluster.admin() as c:
        # The committed 005 concurrency fixtures include evidence and case state.
        before = c.execute("SELECT id,version FROM app.cases ORDER BY id").fetchall()
        decisions = c.execute("SELECT count(*) FROM app.case_decisions").fetchone()[0]
        assert decisions > 0
    command.upgrade(cfg, "app_0002")
    with cluster.admin() as c:
        assert (
            before
            == c.execute("SELECT id,version FROM app.cases ORDER BY id").fetchall()
        )
        assert (
            decisions
            == c.execute("SELECT count(*) FROM app.case_decisions").fetchone()[0]
        )
        assert (
            other_heads
            == c.execute(
                (
                    "SELECT version_num FROM "
                    "workflow.alembic_version UNION ALL SELECT "
                    "version_num FROM evaluation.alembic_version "
                    "ORDER BY 1"
                )
            ).fetchall()
        )
    passed(
        "populated core-to-access forward upgrade preserves data and other histories"
    )
    # Full destructive reconstruction is allowed only in this recorded cluster.
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "app_0001")
    command.upgrade(cfg, "app_0002")
    passed("disposable baseline downgrade/re-upgrade reconstructs application")
    with cluster.admin() as c:
        before = c.execute(
            "SELECT rolname,rolpassword FROM pg_authid WHERE rolname LIKE %s", ("xs_%",)
        ).fetchall()
    bootstrap(target, cluster.admin_url())
    for history in ["app", "workflow", "evaluation"]:
        migrate(target, history)
    with cluster.admin() as c:
        assert (
            before
            == c.execute(
                "SELECT rolname,rolpassword FROM pg_authid WHERE rolname LIKE %s",
                ("xs_%",),
            ).fetchall()
        )
    passed("repeat bootstrap/head preserves credential verifiers and objects")
    with patch(
        "database.manage.migrate", side_effect=RuntimeError("injected init failure")
    ):
        try:
            initialize(target, cluster.admin_url())
        except RuntimeError:
            pass
        else:
            raise AssertionError("Injected initialization failure not reached")
    with cluster.admin() as c:
        for owner in ["xs_app_owner", "xs_workflow_owner", "xs_eval_owner"]:
            assert not c.execute(
                "SELECT has_database_privilege(%s,current_database(),'CREATE')",
                (owner,),
            ).fetchone()[0]
    initialize(target, cluster.admin_url())
    passed("initialization failure/retry revokes every temporary schema-create grant")
    with cluster.admin() as c:
        c.execute("GRANT xs_app TO xs_xs006_workflow")
        try:
            try:
                bootstrap(target, cluster.admin_url())
            except ValueError:
                pass
            else:
                raise AssertionError("Unsafe membership accepted")
        finally:
            c.execute("REVOKE xs_app FROM xs_xs006_workflow")
    passed("bootstrap rejects unexpected capability membership before mutation")
    # A failing test revision lives in a temporary script directory, not history.
    import shutil

    copy = Path(temp) / "failure-migrations"
    shutil.copytree(ROOT / "backend/migrations", copy)
    (copy / "versions/failure.py").write_text(
        (
            "from alembic import "
            "op\nrevision='app_failure'\ndown_revision='app_000"
            "2'\nbranch_labels=None\ndepends_on=None\ndef "
            "upgrade():\n op.execute('CREATE TABLE "
            "app.failure_probe(id integer)')\n "
            "op.execute('SELECT 1/0')\ndef downgrade():\n pass\n"
        )
    )
    bad = configuration(target, "app")
    bad.set_main_option("script_location", str(copy))
    try:
        command.upgrade(bad, "app_failure")
    except DBAPIError:
        pass
    else:
        raise AssertionError("Failing revision unexpectedly passed")
    with cluster.admin() as c:
        assert (
            c.execute("SELECT to_regclass('app.failure_probe')").fetchone()[0] is None
        )
        assert (
            c.execute("SELECT version_num FROM app.alembic_version").fetchone()[0]
            == "app_0002"
        )
        assert c.execute("SELECT pg_try_advisory_xact_lock(55150061)").fetchone()[0]
    passed("failed revision rolls back object/history and releases migration lock")
    with cluster.admin() as c:
        c.execute("ALTER SCHEMA app OWNER TO postgres")
        try:
            try:
                migrate(target, "app")
            except ValueError:
                pass
            else:
                raise AssertionError("Wrong schema owner accepted")
        finally:
            c.execute("ALTER SCHEMA app OWNER TO xs_app_owner")
        c.execute("ALTER TABLE app.alembic_version RENAME TO held_version")
        try:
            try:
                migrate(target, "app")
            except ValueError:
                pass
            else:
                raise AssertionError("Unversioned schema accepted")
        finally:
            c.execute("ALTER TABLE app.held_version RENAME TO alembic_version")
    passed("wrong ownership and unversioned raw-DDL schemas are never auto-stamped")
    with cluster.admin() as c:
        c.execute("ALTER TABLE app.cases DROP CONSTRAINT case_active_request_fk")
        try:
            try:
                migrate(target, "app")
            except ValueError as exc:
                assert "catalog drift" in str(exc)
            else:
                raise AssertionError("Versioned schema drift was silently accepted")
        finally:
            c.execute(
                "ALTER TABLE app.cases ADD CONSTRAINT case_active_request_fk "
                "FOREIGN KEY (organization_id,id,active_request_id) "
                "REFERENCES app.analysis_requests(organization_id,case_id,id) "
                "DEFERRABLE INITIALLY DEFERRED"
            )
    passed("versioned baseline catalog drift rejects upgrade-to-head")

    profile = Path(temp) / ".env.database-profile.json"
    target.save(profile)
    for folder, head in [("backend", "app_0002"), ("agentic-workflow", "wf_0002")]:
        for goal in ["db-current", "db-upgrade"]:
            command_run = subprocess.run(
                ["make", goal, "DB_CONFIG=" + str(profile)],
                cwd=ROOT / folder,
                text=True,
                capture_output=True,
                check=False,
            )
            assert command_run.returncode == 0, command_run.stderr
            if goal == "db-current":
                assert head in command_run.stdout
            assert not any(
                c["password"] in command_run.stdout + command_run.stderr
                for c in target.credentials.values()
            )
    passed("documented service Make current/upgrade commands work without admin")

    with cluster.admin() as c:
        c.execute("BEGIN")
        c.execute("SELECT pg_advisory_xact_lock(55150061)")
        p = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "database.manage",
                "upgrade",
                "--history",
                "app",
                "--config",
                str(profile),
            ],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            deadline = time.monotonic() + 10
            while True:
                c.execute("SELECT pg_stat_clear_snapshot()")
                waiting = c.execute(
                    "SELECT count(*) FROM pg_stat_activity "
                    "WHERE usename='xs_xs006_app_migration' "
                    "AND wait_event='advisory'"
                ).fetchone()[0]
                if waiting:
                    break
                assert p.poll() is None
                if time.monotonic() > deadline:
                    raise AssertionError("No advisory lock waiter observed")
                time.sleep(0.05)
        finally:
            c.execute("COMMIT")
        output, error = p.communicate(timeout=20)
        assert p.returncode == 0, (output, error)
    passed("actual migration login serializes on per-history lock and resumes")


def seed(cluster):
    import re

    sql = (ROOT / "database/tests/login-fixture.sql").read_text()
    sql = re.sub(r"\{uid:(\d+)\}", lambda m: q(int(m[1])), sql)
    with cluster.admin() as c:
        c.execute(sql)


def real_logins(cluster):
    seed(cluster)
    target = cluster.target
    app = helper("backend", "app_db_helper")
    workflow = helper("agentic-workflow", "wf_db_helper")
    owners = ["xs_app_owner", "xs_workflow_owner", "xs_eval_owner", "xs_gate"]
    for purpose in ["app", "auth", "client", "sync", "workflow"]:
        module = workflow if purpose == "workflow" else app
        settings = module.DatabaseSettings(
            url=target.url(purpose).render_as_string(hide_password=False),
            capability=purpose,
        )
        engine = module.make_engine(settings)
        try:
            with engine.begin() as c:
                assert c.scalar(text("SELECT session_user=current_user"))
                assert_error(
                    c,
                    "SELECT * FROM "
                    + ("workflow.jobs" if purpose == "workflow" else "app.documents"),
                )
            with module.transaction(
                engine,
                settings,
                organization_id=str(UUID(int=20010)),
                user_id=str(UUID(int=20001)),
                upload_session_id=str(UUID(int=20060)),
            ) as c:
                assert c.scalar(text("SELECT current_user")) == "xs_" + purpose
                assert_error(
                    c,
                    "SELECT * FROM "
                    + ("app.cases" if purpose == "workflow" else "workflow.jobs"),
                )
                assert_error(c, "SELECT * FROM evaluation.labels")
                assert_error(c, "CREATE TABLE public.unwanted(id integer)")
                for role in [
                    *owners,
                    *[
                        x["username"]
                        for x in target.credentials.values()
                        if x["username"] != target.credentials[purpose]["username"]
                    ],
                ]:
                    assert_error(c, "SET LOCAL ROLE " + role)
                assert_error(
                    c,
                    "UPDATE "
                    + (
                        "workflow.alembic_version"
                        if purpose == "workflow"
                        else "app.alembic_version"
                    )
                    + " SET version_num='tampered'",
                )
                if purpose == "app":
                    assert c.scalar(text("SELECT count(*) FROM app.batches")) == 1
                elif purpose == "auth":
                    assert (
                        c.scalar(
                            text(
                                (
                                    "SELECT count(*) FROM "
                                    "app.credential_lookup('absent@demo.test')"
                                )
                            )
                        )
                        == 0
                    )
                elif purpose == "client":
                    assert c.scalar(text("SELECT count(*) FROM app.documents")) == 1
                    assert_error(c, "SELECT * FROM app.cases")
                    good = (
                        "INSERT INTO "
                        "app.documents(id,organization_id,occurrence_i"
                        "d,storage_key,filename,byte_count,state) "
                        "VALUES(gen_random_uuid(),"
                        f"{q(10)}"
                        ","
                        f"{q(70)}"
                        ",'allowed/client','safe.csv',1,'staged')"
                    )
                    c.execute(text(good))
                    assert_error(
                        c,
                        good.replace("'allowed/client'", "'invalid/validated'").replace(
                            "'staged'", "'validated'"
                        ),
                        "23514",
                    )
                    assert_error(
                        c,
                        good.replace(q(70), q(71)).replace(
                            "'allowed/client'", "'invalid/request'"
                        ),
                    )
                elif purpose == "sync":
                    assert c.scalar(text("SELECT app.sync_claim()")) is None
                    assert_error(c, "SELECT * FROM app.dispatch_candidates()", "42501")
                else:
                    assert c.scalar(text("SELECT count(*) FROM workflow.jobs")) == 0
            # Same pooled physical connection is reused after all three exit paths.
            for exit_path in ["commit", "exception", "sql_error"]:
                try:
                    with module.transaction(
                        engine, settings, organization_id=str(UUID(int=20011))
                    ) as c:
                        if purpose == "app":
                            assert (
                                c.scalar(text("SELECT count(*) FROM app.batches")) == 0
                            )
                        if exit_path == "exception":
                            raise RuntimeError("synthetic exception")
                        if exit_path == "sql_error":
                            c.execute(text("SELECT 1/0"))
                except RuntimeError:
                    pass
                except DBAPIError as exc:
                    assert exc.orig.sqlstate == "22012"
                with engine.begin() as c:
                    assert c.scalar(text("SELECT current_user=session_user"))
                    for name in ["organization_id", "user_id", "upload_session_id"]:
                        assert (
                            c.scalar(
                                text("SELECT nullif(current_setting(:key,true),'')"),
                                {"key": "xsyncrai." + name},
                            )
                            is None
                        )
            passed(
                purpose
                + (
                    ": password login, capability/tenant isolation, "
                    "escalation denial and pool reset"
                )
            )
        finally:
            engine.dispose()
    for history, purpose, owner in [
        ("app", "app_migration", "xs_app_owner"),
        ("workflow", "workflow_migration", "xs_workflow_owner"),
        ("evaluation", "evaluation_migration", "xs_eval_owner"),
    ]:
        engine = create_engine(target.url(purpose), hide_parameters=True)
        try:
            with engine.begin() as c:
                c.exec_driver_sql("SET LOCAL ROLE " + owner)
                if history != "app":
                    assert_error(c, "SELECT * FROM app.cases")
                if history != "workflow":
                    assert_error(c, "SELECT * FROM workflow.jobs")
                if history != "evaluation":
                    assert_error(c, "SELECT * FROM evaluation.labels")
                if history != "app":
                    assert_error(c, "DROP TABLE app.cases")
                if history != "workflow":
                    assert_error(c, "DROP TABLE workflow.jobs")
            migrate(target, history)
            passed(history + ": non-superuser migrator restricted to own schema")
        finally:
            engine.dispose()
    # Prove password authentication is real, not trust under a different username.
    wrong = target.url("client").set(password="deliberately-wrong-password")
    engine = create_engine(wrong, hide_parameters=True)
    try:
        try:
            with engine.connect():
                pass
        except DBAPIError:
            pass
        else:
            raise AssertionError("Incorrect password accepted")
    finally:
        engine.dispose()
    passed("incorrect runtime password rejected by PostgreSQL authentication")


def run():
    reference = DisposableCluster()
    migrated = DisposableCluster()
    try:
        reference.start()
        migrated.start()
        initialize(migrated.target, migrated.admin_url())
        passed("fresh initialization through separate non-superuser migration logins")
        reference_checks(reference, migrated)
        with tempfile.TemporaryDirectory(prefix="xsyncrai006-") as temp:
            lifecycle(migrated, temp)
        with reference.admin() as a, migrated.admin() as b:
            for difference in compare(a, b).values():
                for rows in difference.values():
                    assert all(
                        json.loads(row)[0] in {"app", "workflow"} for row in rows
                    )
        # Make's real upgrade command advances application and workflow to head.
        # Baseline parity was proved before that forward upgrade.
        from runpy import run_path

        validate_current = run_path(str(ROOT / "backend/migrations/catalog_check.py"))[
            "validate"
        ]
        engine = create_engine(
            migrated.target.url("app_migration"), hide_parameters=True
        )
        with engine.begin() as connection:
            connection.exec_driver_sql("SET LOCAL ROLE xs_app_owner")
            validate_current(connection, "app")
        engine.dispose()
        passed(
            "post-upgrade application catalog matches its revision-owned expectation"
        )
        real_logins(migrated)
        from database.verify_registration import run as verify_registration

        verify_registration(migrated, passed)
        from database.verify_verification import run as verify_verification

        verify_verification(migrated, passed)
        from database.verify_sessions import run as verify_sessions

        verify_sessions(migrated, passed)
        from database.verify_recovery import run as verify_recovery

        verify_recovery(migrated, passed)
        from database.verify_authorization import run as verify_authorization

        verify_authorization(migrated, passed)
        from database.verify_intake import run as verify_intake

        verify_intake(migrated, passed)
        from database.verify_normalization import run as verify_normalization

        verify_normalization(migrated)
        passed(
            "024 bounded database I/O, service fences "
            "and atomic typed/source publication"
        )
        with migrated.admin() as c:
            current_business_tables = c.execute(
                "SELECT count(*) FROM pg_tables WHERE schemaname IN "
                "('app','workflow','evaluation') AND tablename<>'alembic_version'"
            ).fetchone()[0]
        print(
            json.dumps(
                {
                    "checks_passed": len(CHECKS),
                    "postgres": "18.6",
                    "reviewed_tables": 51,
                    "migration_tables": 3,
                    "current_business_tables": current_business_tables,
                    "result": "passed",
                }
            )
        )
    finally:
        # Both references are harness-created objects with label/ID checks.
        try:
            migrated.close()
        finally:
            reference.close()
        print("Disposable clusters removed; persistent developer database not used")


if __name__ == "__main__":
    if len(sys.argv) != 1:
        raise SystemExit(
            "Verification accepts no external target; creates its own clusters"
        )
    run()
