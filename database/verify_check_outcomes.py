"""076 acceptance against exclusively owned PostgreSQL; synthetic evidence only."""

# ruff: noqa: E501
import json
import secrets
import tempfile
from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient
from src.accounts import digest
from src.apis import create_app
from src.config import Settings

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_cases import accepted, fixtures
from database.verify_validation import seed


def populate(cluster):
    org, doc = seed(cluster, document_state="validated", admitted=False)
    fs, batch, user = fixtures(cluster, org, doc, 2)
    f = fs[0] | {"doc": doc}
    result, check = accepted(cluster, org, batch, f, check_type="unit_price_vs_po")
    secret = secrets.token_urlsafe(32)
    with cluster.admin() as c:
        c.execute("SET session_replication_role=replica")
        c.execute(
            "UPDATE app.check_results SET canonical_check_id=%s,scope='line' WHERE id=%s",
            (uuid4(), check),
        )
        c.execute("SET session_replication_role=origin")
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
        for _n in range(105):
            key, line = uuid4(), uuid4()
            c.execute(
                "INSERT INTO app.case_lines(id,organization_id,case_id,source_row_id) VALUES(%s,%s,%s,%s)",
                (line, org, f["case"], f["sourcerow"]),
            )
            c.execute(
                "INSERT INTO app.case_line_revisions(id,organization_id,case_id,case_revision_id,line_id,line_number,quantity) VALUES(%s,%s,%s,%s,%s,%s,1.001)",
                (uuid4(), org, f["case"], f["revision"], line, _n + 2),
            )
            c.execute(
                "INSERT INTO app.check_results(id,canonical_check_id,scope,organization_id,case_id,result_id,line_id,check_type,execution_state,result,compared_values) VALUES(%s,%s,'line',%s,%s,%s,%s,'line_arithmetic','completed','pass',%s)",
                (
                    key,
                    key,
                    org,
                    f["case"],
                    result,
                    line,
                    json.dumps({"stated_line_amount": "9007199254740993.012345"}),
                ),
            )
        pending, na = uuid4(), uuid4()
        for key, state, outcome in [
            (pending, "pending", None),
            (na, "completed", "not_applicable"),
        ]:
            c.execute(
                "INSERT INTO app.check_results(id,canonical_check_id,scope,organization_id,case_id,result_id,check_type,subject_key,execution_state,result,compared_values) VALUES(%s,%s,'invoice',%s,%s,%s,'required_fields',%s,%s,%s,'{}')",
                (key, key, org, f["case"], result, str(key), state, outcome),
            )
    # Explicit not-applicable remains excluded even with an unsupported category.
    with cluster.admin() as c:
        issue = uuid4()
        c.execute(
            "INSERT INTO app.issues(id,organization_id,case_id,check_type,subject_key,category) VALUES(%s,%s,%s,'required_fields',%s,'unsupported')",
            (issue, org, f["case"], str(na)),
        )
        c.execute(
            "INSERT INTO app.issue_observations(id,organization_id,case_id,issue_id,check_result_id,scope_fingerprint,scope_version,scope_content,uncertain) VALUES(%s,%s,%s,%s,%s,%s,'synthetic-076',%s,false)",
            (
                uuid4(),
                org,
                f["case"],
                issue,
                na,
                "e" * 64,
                json.dumps({"issue_category": "unsupported"}),
            ),
        )
    return org, f, fs, user, secret, result, check


def run(cluster):
    org, f, fs, user, secret, result, check = populate(cluster)
    with tempfile.TemporaryDirectory(prefix="xs076-") as folder:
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
            base = f"/api/v1/organizations/{org}/cases/{f['case']}/check-outcomes"

            def get(url, code=200):
                r = client.get(url)
                assert r.status_code == code, (url, r.status_code, r.text[:1000])
                assert r.headers["cache-control"] == "no-store"
                return r.json()

            before = snapshot(cluster)
            first = get(base + "?limit=2")
            assert first["totals"] == dict(
                reported="109",
                applicable="108",
                passed="105",
                review_needed="1",
                not_evaluated="2",
                human_resolved="0",
                not_applicable="1",
            ), first["totals"]
            assert [x["display_state"] for x in first["items"]] == [
                "review_needed",
                "not_evaluated",
            ]
            items = list(first["items"])
            next_url = first["next_url"]
            while next_url:
                page = get(next_url)
                assert page["totals"] == first["totals"]
                items.extend(page["items"])
                next_url = page["next_url"]
            assert len(items) == 109 and len({x["id"] for x in items}) == 109
            assert items[-1]["display_state"] == "not_applicable"
            assert sum(x["shared"] for x in items) == 1
            assert any(
                x["compared"].get("stated_line_amount") == "9007199254740993.012345"
                for x in items
            )
            assert all(x["sentence"] is None for x in items)
            assert snapshot(cluster) == before, "GET mutated business data"
            get(base.replace(str(f["case"]), str(uuid4())), 404)
            get(base + "?limit=101", 422)
            get(base + "?limit=1&limit=2", 422)
            get(first["next_url"].replace(str(f["case"]), str(fs[1]["case"])), 422)
            no_analysis = get(base.replace(str(f["case"]), str(fs[1]["case"])))
            assert (
                no_analysis["coverage_reason"] == "no_accepted_analysis"
                and no_analysis["totals"]["passed"] is None
            )
            # An independent administrative lock forces the real runtime timeout path.
            with cluster.admin() as blocker:
                blocker.execute("BEGIN")
                blocker.execute("LOCK TABLE app.check_results IN ACCESS EXCLUSIVE MODE")
                try:
                    get(base, 503)
                finally:
                    blocker.execute("ROLLBACK")
            # Missing applicability capability and oversized exact values fail safely.
            with cluster.admin() as c:
                c.execute(
                    "ALTER FUNCTION app.current_run_resolutions(uuid,uuid) RENAME TO xs076_missing"
                )
            try:
                get(base, 503)
            finally:
                with cluster.admin() as c:
                    c.execute(
                        "ALTER FUNCTION app.xs076_missing(uuid,uuid) RENAME TO current_run_resolutions"
                    )
            with cluster.admin() as c:
                c.execute("SET session_replication_role=replica")
                c.execute(
                    "UPDATE app.check_results SET compared_values=%s WHERE id=%s",
                    (json.dumps({"value": "x" * 4097}), check),
                )
            get(base, 503)
            with cluster.admin() as c:
                c.execute("SET session_replication_role=replica")
                c.execute(
                    "UPDATE app.check_results SET compared_values='{}' WHERE id=%s",
                    (check,),
                )
            with cluster.admin() as c:
                c.execute("SET session_replication_role=replica")
                c.execute(
                    "UPDATE app.check_results SET canonical_check_id=NULL WHERE id=%s",
                    (check,),
                )
            legacy = get(base)
            assert (
                legacy["coverage_reason"] == "identity_unavailable"
                and legacy["totals"]["reported"] is None
            )
            # Keep all legacy checks traversable despite unavailable totals.
            legacy = get(base + "?limit=2")
            legacy_items = list(legacy["items"])
            while legacy["next_url"]:
                legacy = get(legacy["next_url"])
                legacy_items.extend(legacy["items"])
            assert (
                len(legacy_items) == 109 and len({i["id"] for i in legacy_items}) == 109
            )

            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.cases SET version=version+1,accepted_is_stale=true WHERE id=%s",
                    (f["case"],),
                )
            get(first["next_url"], 409)
            stale = get(base)
            assert not stale["current"] and all(
                x["display_state"] != "human_resolved" for x in stale["items"]
            )
            with cluster.admin() as c:
                c.execute("DELETE FROM app.memberships WHERE user_id=%s", (user,))
            get(base, 403)
    print(
        "PASS 076 real database: global priority, 109 checks, exact totals, shared deduplication, unknown coverage, stale/conflict/authorization and read-only fingerprints",
        flush=True,
    )


def snapshot(cluster):
    with cluster.admin() as c:
        return [
            c.execute(
                "SELECT md5(coalesce(string_agg(row_to_json(x)::text,'' ORDER BY id),'')) FROM app."
                + t
                + " x"
            ).fetchone()[0]
            for t in [
                "cases",
                "check_results",
                "case_decisions",
                "analysis_requests",
                "case_events",
            ]
        ]


def connected(cluster, client, principal, fixture, source_bytes):
    from unittest.mock import patch

    from database import verify_decisions

    post = client.post
    resolutions = []

    def observed(path, **kwargs):
        is_decision = str(path).endswith("/decisions")
        base = str(path).removesuffix("/decisions") if is_decision else None
        before = client.get(base + "/check-outcomes?limit=100").json() if base else None
        r = post(path, **kwargs)
        if is_decision and r.status_code == 200:
            after_response = client.get(base + "/check-outcomes?limit=100")
            assert after_response.status_code == 200, after_response.text
            after = after_response.json()
            assert after["totals"]["passed"] == before["totals"]["passed"]
            if kwargs.get("json", {}).get("kind") == "resolve":
                resolved = [
                    i for i in after["items"] if i["display_state"] == "human_resolved"
                ]
                assert resolved, after
                assert all(
                    i["result"] == "fail"
                    and i["issue_category"] == "business"
                    and i["receipt_url"]
                    for i in resolved
                )
                for item in resolved:
                    receipt = client.get(item["receipt_url"])
                    assert (
                        receipt.status_code == 200
                        and receipt.json()["kind"] == "resolve"
                    )
                resolutions.append(len(resolved))
                assert int(after["totals"]["human_resolved"]) == len(resolved)
            else:
                assert (
                    after["totals"]["human_resolved"]
                    == before["totals"]["human_resolved"]
                )
            if before.get("next_url"):
                assert client.get(before["next_url"]).status_code == 409
        return r

    with patch.object(client, "post", observed):
        verify_decisions.connected(cluster, client, principal, fixture, source_bytes)
    assert resolutions and max(resolutions) > 1, resolutions
    print(
        "PASS 076 real scoped decisions: partial/multiple human resolutions, immutable pass counts, receipt authority and correction/rerun recovery",
        flush=True,
    )


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projection-only", action="store_true")
    args = parser.parse_args()
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url())
        run(cluster)
        from database.verify_analysis_requests import run as requests

        if not args.projection_only:
            requests(cluster, sync_check=connected)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
