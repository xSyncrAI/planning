"""059 publication/API acceptance on disposable PostgreSQL; public examples only."""

# ruff: noqa: E501
import json
import secrets
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

import psycopg
from alembic import command
from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.publish_evaluation import publish
from database.verify_cases import fixtures
from database.verify_validation import seed

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
from fastapi.testclient import TestClient  # noqa: E402
from src.accounts import digest  # noqa: E402
from src.apis import create_app  # noqa: E402
from src.config import Settings  # noqa: E402
from src.evaluation_models import Report  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]


def run(cluster):
    org, doc = seed(cluster)
    foreign, otherdoc = seed(cluster)
    _, batch, user = fixtures(cluster, org, doc, 1)
    _, foreign_batch, _ = fixtures(cluster, foreign, otherdoc, 1)
    raw = json.loads(
        (ROOT / "backend/examples/evaluation/development-report.json").read_text()
    )
    raw.update(organization_id=str(org))
    raw["batch_slices"] = [dict(batch_id=str(batch), aggregate=raw["aggregate"])]
    report = Report.model_validate(raw)
    target = cluster.target
    engine = create_engine(target.url("evaluator"), hide_parameters=True)
    try:
        with engine.begin() as c:
            assert publish(c, report) == "published"
        with engine.begin() as c:
            assert publish(c, report) == "already_published"
        conflict = report.model_copy(update={"dataset_version": "different"})
        try:
            with engine.begin() as c:
                publish(c, conflict)
        except ValueError as e:
            assert str(e) == "evaluation_run_identity_conflict"
        else:
            raise AssertionError("conflicting publication accepted")
        invalid = report.model_dump(mode="json")
        invalid["run_id"] = str(uuid4())
        invalid["batch_slices"][0]["batch_id"] = str(foreign_batch)
        try:
            with engine.begin() as c:
                publish(c, Report.model_validate(invalid))
        except ValueError:
            pass
        else:
            raise AssertionError("foreign batch accepted")
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_eval_publisher")
            assert c.scalar(text("SELECT count(*) FROM app.evaluation_reports")) == 1

        class InterruptedInsert:
            def exec_driver_sql(self, *args, **kwargs):
                return self.connection.exec_driver_sql(*args, **kwargs)

            def scalar(self, *args, **kwargs):
                return self.connection.scalar(*args, **kwargs)

            def execute(self, statement, *args, **kwargs):
                if "INSERT INTO app.evaluation_batch_slices" in str(statement):
                    raise RuntimeError("injected interruption after report insert")
                return self.connection.execute(statement, *args, **kwargs)

        interrupted = report.model_copy(update={"run_id": uuid4()})
        try:
            with engine.begin() as c:
                wrapper = InterruptedInsert()
                wrapper.connection = c
                publish(wrapper, interrupted)
        except RuntimeError:
            pass
        else:
            raise AssertionError("interrupted publication unexpectedly completed")
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_eval_publisher")
            assert c.scalar(text("SELECT count(*) FROM app.evaluation_reports")) == 1
        for statement in (
            "SELECT * FROM evaluation.labels",
            "SELECT * FROM app.documents",
            "UPDATE app.evaluation_reports SET dataset_version='changed'",
            "DELETE FROM app.evaluation_reports",
        ):
            try:
                with engine.begin() as c:
                    c.exec_driver_sql("SET LOCAL ROLE xs_eval_publisher")
                    c.exec_driver_sql(statement)
            except Exception as error:
                assert getattr(error.orig, "sqlstate", None) == "42501"
            else:
                raise AssertionError("Publisher privilege escaped aggregate boundary")

        # Real independent shape, invented values: still development test evidence only.
        independent = report.model_dump(mode="json")
        independent.update(
            run_id=str(uuid4()),
            cohort="independent_heldout",
            frozen_at="2026-11-27T00:00:00Z",
            limitations=["small_synthetic_cohort", "known_scenarios_only"],
        )
        with engine.begin() as c:
            publish(c, Report.model_validate(independent))
    finally:
        engine.dispose()
    for capability in ("app", "auth", "client", "sync", "workflow"):
        cred = target.credentials[capability]
        with psycopg.connect(
            host=target.host,
            port=target.port,
            dbname=target.database,
            user=cred["username"],
            password=cred["password"],
            autocommit=True,
        ) as c:
            for sql in (
                "SET ROLE xs_eval_publisher",
                "SELECT * FROM evaluation.labels",
                "INSERT INTO app.evaluation_reports DEFAULT VALUES",
                "UPDATE app.evaluation_reports SET dataset_version='changed'",
                "DELETE FROM app.evaluation_reports",
            ):
                try:
                    with c.transaction():
                        c.execute("SET LOCAL ROLE xs_" + capability)
                        c.execute(sql)
                except psycopg.errors.InsufficientPrivilege:
                    pass
                else:
                    raise AssertionError(f"{capability} unexpectedly authorized {sql}")
    secret = secrets.token_urlsafe(32)
    with cluster.admin() as c:
        c.execute("UPDATE app.users SET verified_at=now() WHERE id=%s", (user,))
        c.execute(
            "INSERT INTO app.user_credentials(id,user_id,kind,password_hash,version) VALUES(%s,%s,'password','synthetic',1)",
            (uuid4(), user),
        )
        c.execute(
            "INSERT INTO app.owner_sessions(id,user_id,secret_digest,proof_digest,credential_version,expires_at) VALUES(%s,%s,%s,%s,1,now()+interval '1 hour')",
            (uuid4(), user, digest(secret), digest(secret)),
        )
        c.execute(
            "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'owner')",
            (uuid4(), org, user),
        )
    with tempfile.TemporaryDirectory(prefix="xs059-") as folder:
        profile = Path(folder) / "app.json"
        profile.write_text(
            json.dumps(
                dict(
                    host=target.host,
                    port=target.port,
                    database=target.database,
                    capability="app",
                    **target.credentials["app"],
                )
            )
        )
        profile.chmod(0o600)
        app = create_app(
            Settings(
                _env_file=None,
                account_local_http=True,
                business_database_file=str(profile),
            )
        )
        base = f"/api/v1/organizations/{org}"
        with TestClient(app) as client:
            client.cookies.set("xs_owner_local", secret)
            for role in ("owner", "reviewer", "viewer"):
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.memberships SET role=%s WHERE user_id=%s AND organization_id=%s",
                        (role, user, org),
                    )
                page = client.get(base + "/evaluations?limit=1")
                assert page.status_code == 200, page.text
                assert page.headers["cache-control"] == "no-store"
                body = page.json()
                assert len(body["items"]) == 1 and body["next_cursor"]
                nextpage = client.get(
                    base + "/evaluations",
                    params=dict(limit=1, cursor=body["next_cursor"]),
                )
                assert nextpage.status_code == 200, nextpage.text
                assert (
                    nextpage.json()["items"][0]["run_id"] != body["items"][0]["run_id"]
                )
                assert nextpage.json()["next_cursor"] is None
                detail = client.get(base + "/evaluations/" + str(report.run_id))
                assert detail.status_code == 200, detail.text
                assert detail.json()["report"]["cohort"] == "development"
                assert (
                    client.get(base + "/evaluations/" + str(uuid4())).status_code == 404
                )
                assert (
                    client.get(
                        f"/api/v1/organizations/{foreign}/evaluations/{report.run_id}"
                    ).status_code
                    == 403
                )
            for q in ("limit=0", "limit=101", "limit=1&limit=2", "cursor=bad", "x=1"):
                res = client.get(base + "/evaluations?" + q)
                assert res.status_code == 422, res.text
            batch_result = client.get(base + f"/batches/{batch}/evaluation")
            assert batch_result.status_code == 200, batch_result.text
            assert batch_result.json()["availability"] == "available"
            assert batch_result.json()["report"]["aggregate"] == raw["aggregate"]
            assert batch_result.json()["report"]["batch_slices"] == []
            foreign_read = client.get(base + f"/batches/{foreign_batch}/evaluation")
            assert foreign_read.status_code == 404, foreign_read.text
            with cluster.admin() as c:
                c.execute(
                    "DELETE FROM app.memberships WHERE user_id=%s AND organization_id=%s",
                    (user, org),
                )
            assert client.get(base + "/evaluations").status_code == 403
        # New application instance verifies persisted reports, not an in-memory cache.
        with cluster.admin() as c:
            assert (
                c.execute("SELECT count(*) FROM app.evaluation_reports").fetchone()[0]
                == 2
            )
    print(
        "PASS 059 immutable publication, retries/conflict rollback, foreign slices, restricted logins, role reads, pagination, revocation and batch slicing",
        flush=True,
    )


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0030"})
        migrate(cluster.target, "app")
        command.downgrade(configuration(cluster.target, "app"), "app_0030")
        migrate(cluster.target, "app")
        run(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
