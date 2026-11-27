"""041 history acceptance on harness-owned PostgreSQL and deterministic workflow."""

# Keep fixture SQL readable.
# ruff: noqa: E501

import json
from unittest.mock import patch
from uuid import uuid4

from alembic import command

from database import verify_decisions
from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.verify_analysis_requests import run as run_requests


def pages(client, url):
    items = []
    while url:
        r = client.get(url)
        assert r.status_code == 200, (url, r.text)
        body = r.json()
        items.extend(body["items"])
        url = body["next_url"]
    return items


def exact(client, item):
    url = item["value_url"]
    parts = []
    while url:
        r = client.get(url)
        assert r.status_code == 200, (url, r.text)
        body = r.json()
        parts.append(body["text"])
        url = body["next_url"]
    return json.loads("".join(parts))


def inspect(cluster, client, p, case):
    base = f"/api/v1/organizations/{p.organization_id}/cases/{case}"
    revisions = pages(client, base + "/revisions?limit=1")
    assert revisions and len({v["id"] for v in revisions}) == len(revisions)
    for revision in revisions:
        r = client.get(revision["detail_url"])
        assert r.status_code == 200, r.text
        assert r.json()["items"][0]["id"] == revision["id"]
    runs = pages(client, base + "/runs?limit=1")
    assert runs and len({v["id"] for v in runs}) == len(runs)
    assert sum(v["active"] for v in runs) == 1
    for run in runs:
        r = client.get(run["detail_url"])
        assert r.status_code == 200, r.text
        detail = r.json()
        assert detail["run"]["id"] == run["id"]
        for kind in (
            "inputs",
            "checks",
            "explanation",
            "citations",
            "participations",
            "decisions",
        ):
            items = pages(client, detail[kind + "_url"] + "?limit=1")
            for item in items:
                value = exact(client, item)
                assert isinstance(value, dict)
            if kind == "inputs":
                assert items
            if kind == "checks" and run["availability"] == "available":
                assert items, "supported retained result lost checks"
        if detail["versions_url"]:
            r = client.get(detail["versions_url"])
            assert r.status_code == 200, r.text
        # Foreign selectors never fall back to this run's current result.
        assert client.get(base + "/runs/" + str(uuid4())).status_code == 404
    with cluster.admin() as c:
        count = c.execute(
            "SELECT count(*) FROM app.analysis_requests WHERE case_id=%s", (case,)
        ).fetchone()[0]
        assert count == len(runs)
        for run in runs:
            accepted = c.execute(
                "SELECT complete FROM app.run_acceptances WHERE request_id=%s",
                (run["id"],),
            ).fetchone()
            if accepted:
                assert accepted[0]
    print(
        "PASS 041 exact prior revisions/runs, findings, source fragments, receipt links and applicability",
        flush=True,
    )


def authority_checks(cluster, client, p, case):
    from sqlalchemy import create_engine, text

    base = f"/api/v1/organizations/{p.organization_id}/cases/{case}"
    for role in ("reviewer", "viewer"):
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.memberships SET role=%s WHERE organization_id=%s AND user_id=%s",
                (role, p.organization_id, p.user_id),
            )
        assert client.get(base + "/runs").status_code == 200
    with cluster.admin() as c:
        c.execute(
            "UPDATE app.memberships SET revoked_at=clock_timestamp() WHERE organization_id=%s AND user_id=%s",
            (p.organization_id, p.user_id),
        )
    assert client.get(base + "/runs").status_code == 403
    with cluster.admin() as c:
        c.execute(
            "UPDATE app.memberships SET role='owner',revoked_at=NULL WHERE organization_id=%s AND user_id=%s",
            (p.organization_id, p.user_id),
        )
    assert client.get(base + "/runs?limit=0").status_code == 422
    assert client.get(base + "/runs?limit=1&limit=2").status_code == 422
    assert client.get(base + "/runs?private=x").status_code == 422
    assert client.get(
        base.replace(str(p.organization_id), str(uuid4())) + "/runs"
    ).status_code in (403, 404)
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)
    try:
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                ),
                dict(org=str(p.organization_id), uid=str(p.user_id)),
            )
            assert (
                c.scalar(
                    text(
                        "SELECT count(*) FROM app.run_acceptances WHERE organization_id<>:org"
                    ),
                    dict(org=p.organization_id),
                )
                == 0
            )
            assert not c.scalar(
                text(
                    "SELECT has_function_privilege(current_user,'app.run_resolution_state(uuid,uuid,uuid)','EXECUTE')"
                )
            )
    finally:
        engine.dispose()
    with cluster.admin() as c:
        c.execute(
            "ALTER FUNCTION app.current_run_resolutions(uuid,uuid) RENAME TO verify_history_unavailable"
        )
    try:
        assert client.get(base + "/runs").status_code == 503
    finally:
        with cluster.admin() as c:
            c.execute(
                "ALTER FUNCTION app.verify_history_unavailable(uuid,uuid) RENAME TO current_run_resolutions"
            )
    print(
        "PASS 041 reviewer/viewer reads, revoked authority, foreign identity, query denial, restricted-role tenant isolation and capability absence",
        flush=True,
    )


def connected(cluster, client, p, fixture, source_bytes):
    original = verify_decisions.decisions

    def observed(cluster, client, p, **kwargs):
        authority_checks(cluster, client, p, kwargs["case"])
        inspect(cluster, client, p, kwargs["case"])
        base = f"/api/v1/organizations/{p.organization_id}/cases/{kwargs['case']}"
        selected = pages(client, base + "/runs")[-1]
        prior = pages(client, selected["detail_url"] + "/inputs")[0]["value_url"]
        original(cluster, client, p, **kwargs)
        assert client.get(prior).status_code == 409
        inspect(cluster, client, p, kwargs["case"])

    from src.sync_store import SyncStore

    original_owned = SyncStore.owned
    injected = False

    def owned(store, function, job, **params):
        nonlocal injected
        if function == "business_promote" and not injected:
            with cluster.admin() as c:
                info = c.execute(
                    "SELECT c.accepted_result_id,c.version,c.last_accepted_outcome FROM app.analysis_requests r JOIN app.cases c ON c.id=r.case_id WHERE r.id=%s",
                    (job["request_id"],),
                ).fetchone()
                c.execute(
                    "CREATE FUNCTION app.verify_history_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'injected041'; END $$"
                )
                c.execute(
                    "CREATE TRIGGER verify_history_fault BEFORE INSERT ON app.run_acceptances FOR EACH ROW EXECUTE FUNCTION app.verify_history_fault()"
                )
            try:
                try:
                    # The surrounding 050 harness treats every unexpected SQL error
                    # as fatal. Bypass only its diagnostic observer for this
                    # deliberately injected transaction, retaining real DB calls.
                    with patch.object(
                        store,
                        "call",
                        lambda function, **kw: SyncStore.call(store, function, **kw),
                    ):
                        original_owned(store, function, job, **params)
                except Exception as exc:
                    assert "injected041" in str(getattr(exc, "orig", exc))
                    with cluster.admin() as c:
                        assert (
                            c.execute(
                                "SELECT c.accepted_result_id,c.version,c.last_accepted_outcome FROM app.analysis_requests r JOIN app.cases c ON c.id=r.case_id WHERE r.id=%s",
                                (job["request_id"],),
                            ).fetchone()
                            == info
                        )
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.run_acceptances WHERE request_id=%s",
                                (job["request_id"],),
                            ).fetchone()[0]
                            == 0
                        )
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.case_events WHERE request_id=%s AND event_type='analysis_accepted'",
                                (job["request_id"],),
                            ).fetchone()[0]
                            == 0
                        )
                    injected = True
                else:
                    raise AssertionError("041 acceptance fault did not fire")
            finally:
                with cluster.admin() as c:
                    c.execute(
                        "DROP TRIGGER verify_history_fault ON app.run_acceptances"
                    )
                    c.execute("DROP FUNCTION app.verify_history_fault()")
            print(
                "PASS 041 acceptance observation fault atomically rolls back case, result and history; original claim retries",
                flush=True,
            )
        return original_owned(store, function, job, **params)

    with (
        patch("database.verify_decisions.decisions", observed),
        patch.object(SyncStore, "owned", owned),
    ):
        verify_decisions.connected(cluster, client, p, fixture, source_bytes)
    assert injected


def migration_checks(cluster):
    from database.verify_cases import fixtures
    from database.verify_validation import seed

    org, doc = seed(cluster)
    cases, _, _ = fixtures(cluster, org, doc, 1)
    # Test the 041 empty roundtrip at its own revision before later
    # forward-only progress migrations make every downgrade intentionally fail.
    migrate(cluster.target, "app", "app_0029")
    command.downgrade(configuration(cluster.target, "app"), "app_0028")
    migrate(cluster.target, "app")
    with cluster.admin() as c:
        assert (
            c.execute(
                "SELECT count(*) FROM app.cases WHERE id=%s", (cases[0]["case"],)
            ).fetchone()[0]
            == 1
        )
        assert c.execute("SELECT count(*) FROM app.run_acceptances").fetchone()[0] == 0
        for table in ("run_acceptances", "run_resolution_observations"):
            assert c.execute(
                "SELECT relrowsecurity AND relforcerowsecurity FROM pg_class WHERE oid=%s::regclass",
                ("app." + table,),
            ).fetchone()[0]
            assert not c.execute(
                "SELECT has_table_privilege('xs_app',%s,'INSERT')", ("app." + table,)
            ).fetchone()[0]
    print(
        "PASS 041 populated adoption, empty roundtrip, catalog parity, RLS and narrow grants",
        flush=True,
    )


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0028"})
        migration_checks(cluster)
        run_requests(cluster, sync_check=connected)
        try:
            command.downgrade(configuration(cluster.target, "app"), "app_0028")
        except ValueError as exc:
            assert "history must be retained" in str(exc)
        else:
            raise AssertionError("populated history downgrade accepted")
        print("PASS 041 retained history downgrade refusal", flush=True)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
