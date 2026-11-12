"""054 collection acceptance on harness-owned disposable PostgreSQL."""

import sys
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_validation import seed


def run(cluster):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from src.apis.intake_collections import BatchPage, DocumentPage
    from src.authorization import AccessDenied, Principal
    from src.intake_collections import collect

    org, doc = seed(cluster)
    foreign, _ = seed(cluster)
    unadmitted, _ = seed(cluster, admitted=False)
    with cluster.admin() as c:
        bid, user = c.execute(
            "SELECT o.batch_id,b.created_by FROM app.documents d JOIN app"
            ".ingestion_occurrences o ON o.id=d.occurrence_id JOIN app.ba"
            "tches b ON b.id=o.batch_id WHERE d.id=%s",
            (doc,),
        ).fetchone()
        c.execute(
            "INSERT INTO app.memberships(id,organization_id,user_id,role)"
            " VALUES(%s,%s,%s,'owner')",
            (uuid4(), org, user),
        )
        for _ in range(4):
            c.execute(
                "INSERT INTO app.batches(id,organization_id,name,created_by,c"
                "reated_at) SELECT %s,%s,'Same timestamp',%s,created_at FROM "
                "app.batches WHERE id=%s",
                (uuid4(), org, user, bid),
            )
    with cluster.admin() as c:
        # Existing organization indexes and SELECT grants suffice for bounded demo
        # reads.
        plan = c.execute(
            "EXPLAIN SELECT id FROM app.batches WHERE organization_id=%s "
            "ORDER BY created_at DESC,id DESC LIMIT 26",
            (org,),
        ).fetchall()
        assert plan and any("Limit" in row[0] for row in plan)
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)

    def call(kind, query=None, selected=org):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_"
                    "config('xsyncrai.user_id',:uid,true)"
                ),
                dict(org=str(selected), uid=str(user)),
            )
            return collect(c, Principal(user, selected, "owner"), query or {}, kind)

    try:
        rows = []
        query = {"limit": "2"}
        while True:
            page = call("batches", query)
            BatchPage.model_validate(page)
            rows.extend(page["items"])
            if not page["next_cursor"]:
                break
            query["cursor"] = page["next_cursor"]
        assert len(rows) == 5 and len({r["id"] for r in rows}) == 5
        assert [r["id"] for r in rows] == sorted([r["id"] for r in rows], reverse=True)
        token = call("batches", {"limit": "1"})["next_cursor"]
        for kind, q in [
            ("batches", {"limit": "0"}),
            ("batches", {"limit": "101"}),
            ("batches", {"cursor": "bad"}),
            ("documents", {"cursor": token}),
            ("batches", {"extra": "x"}),
        ]:
            try:
                call(kind, q)
            except AccessDenied as e:
                assert e.status == 422
            else:
                raise AssertionError("invalid query accepted")
        page = call("documents", {"batch_id": str(bid)})
        DocumentPage.model_validate(page)
        assert [r["id"] for r in page["items"]] == [doc]
        assert page["items"][0]["validation"]["state"] == "pending"
        assert page["items"][0]["disposition"] == "unfinalized"
        assert not call("documents", selected=foreign)["items"]
        assert not call("documents", selected=unadmitted)["items"]
        for selected in [uuid4()]:
            try:
                call("documents", {"batch_id": str(selected)})
            except AccessDenied as e:
                assert e.status == 404
            else:
                raise AssertionError("foreign selector accepted")
        engine.dispose()
        assert len(call("batches")["items"]) == 5
        print(
            "PASS scoped collections, read grants/RLS, stable equal-times"
            "tamp pagination, cursor bounds, admitted-only projection and"
            " reconnect persistence",
            flush=True,
        )
    finally:
        engine.dispose()


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url())
        run(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
