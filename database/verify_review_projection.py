"""077 real PostgreSQL read-projection checks in an exclusively owned cluster."""

# Keep SQL and observed-result messages intact.
# ruff: noqa: E501

import json
import tempfile
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from src.apis import create_app
from src.config import Settings

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_check_outcomes import populate, snapshot


def run(cluster):
    org, fixture, peers, user, secret, result, check = populate(cluster)
    with tempfile.TemporaryDirectory(prefix="xs077-projection-") as folder:
        profile = Path(folder) / "app.json"
        profile.write_text(
            json.dumps(
                dict(
                    host=cluster.target.host,
                    port=cluster.target.port,
                    database=cluster.target.database,
                    capability="app",
                    **cluster.target.credentials["app"],
                )
            )
        )
        profile.chmod(0o600)
        with TestClient(
            create_app(
                Settings(
                    _env_file=None,
                    account_local_http=True,
                    business_database_file=str(profile),
                )
            )
        ) as client:
            client.cookies.set("xs_owner_local", secret)
            base = f"/api/v1/organizations/{org}/cases"

            def get(path, status=200):
                response = client.get(path)
                assert response.status_code == status, (
                    path,
                    response.status_code,
                    response.text[:2000],
                )
                return response.json()

            before = snapshot(cluster)
            page = get(base + "?limit=100")
            row = next(r for r in page["items"] if r["id"] == str(fixture["case"]))
            summary = row["reconciliation_result"]
            assert summary["available"] and summary["totals"] == dict(
                reported="109",
                passed="105",
                review_needed="1",
                not_evaluated="2",
                human_resolved="0",
            ), summary
            assert "price" in summary["categories"]
            assert (
                next(r for r in page["items"] if r["id"] == str(peers[1]["case"]))[
                    "reconciliation_result"
                ]["reason"]
                == "no_accepted_analysis"
            )
            context = get(base + "/review-context")
            assert context["candidate"]["id"] == str(fixture["case"]), context
            assert context["batch"]["basis"] == "suggested_review_batch"
            assert len(context["evidence"]) <= 4
            assert (
                get(base + "/review-context?batch_id=" + row["batch_id"])["batch"][
                    "basis"
                ]
                == "selected_batch"
            )
            empty = get(base + "/review-context?q=no-matching-invoice")
            assert (
                empty["availability"] == "no_actionable_matches"
                and empty["candidate"] is None
                and empty["batch"] is None
            )
            empty_batch = get(
                base
                + "/review-context?q=no-matching-invoice&batch_id="
                + row["batch_id"]
            )
            assert (
                empty_batch["candidate"] is None
                and empty_batch["batch"]["id"] == row["batch_id"]
            )
            for query in (
                "limit=1",
                "cursor=x",
                "q=x&q=y",
                "cohort=review_required&status=awaiting_review",
            ):
                get(base + "/review-context?" + query, 422)
            get(base.replace(str(org), str(uuid4())) + "/review-context", 403)
            assert snapshot(cluster) == before, "Read projections mutated business data"
            # Exercise a large selected page and inspect the actual aggregate plan.
            from types import SimpleNamespace

            from sqlalchemy import event
            from sqlalchemy.engine import Engine

            from database.verify_cases import fixtures

            fixtures(SimpleNamespace(admin=cluster.admin), org, fixture["doc"], 1000)
            with cluster.admin() as c:
                c.execute(
                    "ANALYZE app.cases, app.source_records, app.case_revisions, app.case_decisions, app.check_results"
                )
            captured = []

            def capture(_conn, _cursor, statement, parameters, _context, _many):
                if statement.startswith("WITH selected(id,result_id"):
                    captured.append((statement, parameters))

            def failure(context):
                print(
                    "BULK database error",
                    str(context.original_exception)[:500],
                    context.statement[:180],
                    flush=True,
                )

            event.listen(Engine, "handle_error", failure)
            event.listen(Engine, "before_cursor_execute", capture)
            try:
                response = client.get(base + "?limit=100")
                if response.status_code != 200:
                    print("BULK query capture count", len(captured), flush=True)
                bulk = response.json()
            finally:
                event.remove(Engine, "before_cursor_execute", capture)
                event.remove(Engine, "handle_error", failure)
            assert len(captured) == 1, response.text
            with cluster.admin() as c:
                c.execute(
                    "SELECT set_config('xsyncrai.organization_id',%s,true),set_config('xsyncrai.user_id',%s,true)",
                    (str(org), str(user)),
                )
                plan = c.execute(
                    "EXPLAIN (ANALYZE,BUFFERS,FORMAT JSON) " + captured[0][0],
                    captured[0][1],
                ).fetchone()[0][0]
            assert response.status_code == 200, (response.text, plan)
            assert len(bulk["items"]) == 100 and bulk["next_url"]
            assert plan["Plan"]["Actual Rows"] == 100
            print(
                "PASS 077 single aggregate for 100 of 1002 cases; EXPLAIN execution ms "
                + str(plan["Execution Time"]),
                flush=True,
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.cases SET accepted_is_stale=true WHERE id=%s",
                    (fixture["case"],),
                )
            stale = get(base + "/" + str(fixture["case"]))["reconciliation_result"]
            assert stale["current"] is False and stale["totals"]["passed"] == "105"
            with cluster.admin() as c:
                c.execute(
                    "DELETE FROM app.memberships WHERE organization_id=%s AND user_id=%s",
                    (org, user),
                )
            get(base + "/review-context", 403)
    print(
        "PASS 077 bounded queue results/context, shared cohort, exact counts, scope, no-actionable/selected batch, validation, tenant authority, stale history and read-only fingerprints",
        flush=True,
    )


def connected(cluster, client, principal, fixture, source_bytes):
    from unittest.mock import patch

    from database.verify_check_outcomes import connected as verify_connected

    post = client.post
    observed = []

    def checked(path, **kwargs):
        response = post(path, **kwargs)
        if str(path).endswith("/decisions") and response.status_code == 200:
            case_base = str(path).removesuffix("/decisions")
            cases_base, case_id = case_base.rsplit("/", 1)
            outcomes = client.get(case_base + "/check-outcomes?limit=100")
            rows = client.get(cases_base + "?limit=100")
            assert outcomes.status_code == rows.status_code == 200, (
                outcomes.status_code,
                rows.status_code,
                rows.text[:500],
            )
            row = next(r for r in rows.json()["items"] if r["id"] == case_id)
            summary = row["reconciliation_result"]
            if summary["available"]:
                assert all(
                    summary["totals"][k] == outcomes.json()["totals"][k]
                    for k in summary["totals"]
                )
                if kwargs.get("json", {}).get("kind") == "resolve":
                    assert int(summary["totals"]["human_resolved"]) > 0
                    observed.append(case_id)
        return response

    with patch.object(client, "post", checked):
        verify_connected(cluster, client, principal, fixture, source_bytes)
    assert observed
    print(
        "PASS 077 queue projection agrees with proven human resolutions and unchanged deterministic pass totals",
        flush=True,
    )


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url())
        from database.verify_analysis_requests import run as requests

        requests(cluster, sync_check=connected)
        run(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
