"""026 real scanner, persistence and scoped inspection on a disposable project."""

import secrets
import tempfile

from scripts.verify_content_demo import exercise
from scripts.verify_demo import Project, check, passed


def inspection(project, client, foreign, path, fpath, batch, ids):
    base = path.rsplit("/batches", 1)[0]
    events = client.get(path + "/" + batch + "/audit-events", params={"limit": 100})
    check(events.status_code == 200, "batch history accessible")
    types = {e["event_type"] for e in events.json()["items"]}
    check(
        {
            "intake_admitted",
            "validation_claimed",
            "validation_succeeded",
            "normalization_succeeded",
        }
        <= types,
        "connected live intake lifecycle",
    )
    for i, doc in enumerate(ids):
        url = base + "/documents/" + doc + "/provenance"
        r = client.get(url)
        check(r.status_code == 200, "provenance envelope")
        expected = [
            "deferred",
            "failed",
            "available",
            "failed",
            "available",
            "unavailable",
        ][i]
        check(r.json()["availability"] == expected, "explicit availability " + str(i))
        if expected != "available":
            check(r.json()["items"] == [], "no fabricated or unsafe fields")
        else:
            items = []
            cursor = None
            while True:
                page = client.get(
                    url, params={"limit": 2, **({"cursor": cursor} if cursor else {})}
                )
                check(len(page.content) <= 1024 * 1024, "bounded serialized response")
                items.extend(page.json()["items"])
                cursor = page.json()["next_cursor"]
                if cursor is None:
                    break
            with project.db() as c:
                expected_refs = {
                    str(row[0]): row[1]
                    for row in c.execute(
                        "SELECT normalization_reference_id,text_raw FROM app.field_provenance WHERE document_id=%s",
                        (doc,),
                    )
                }
            actual = {}
            for item in items:
                ref = item["normalization_reference_id"]
                actual[ref] = actual.get(ref, "") + item["text_raw"]
                check(
                    item["uncertainty"] == {"status": "not_applicable"},
                    "honest deterministic uncertainty",
                )
            check(actual == expected_refs, "exact retained citations")
        denied = foreign.get(
            fpath.rsplit("/batches", 1)[0] + "/documents/" + doc + "/provenance"
        )
        check(denied.status_code == 404, "tenant isolation")
    if not getattr(project, "backfill_verified", False):
        from sqlalchemy import create_engine
        from sqlalchemy.engine import URL

        from database.provenance_backfill import batch as adopt

        with project.db() as c:
            c.execute("ALTER TABLE app.field_provenance DISABLE TRIGGER USER")
            c.execute(
                "DELETE FROM app.field_provenance WHERE id IN (SELECT id FROM app.field_provenance WHERE normalization_reference_id IS NOT NULL LIMIT 3)"
            )
            c.execute("ALTER TABLE app.field_provenance ENABLE TRIGGER USER")
        check(
            client.get(base + "/documents/" + ids[2] + "/provenance").status_code
            == 503,
            "missing adoption denies partial provenance",
        )
        check(
            client.get(path + "/" + batch + "/audit-events").status_code == 503,
            "missing adoption denies partial history",
        )
        profile = project.profile()
        credentials = profile["credentials"]["app_migration"]
        engine = create_engine(
            URL.create(
                "postgresql+psycopg",
                username=credentials["username"],
                password=credentials["password"],
                host="127.0.0.1",
                port=project.ports["DB"],
                database=profile["database"],
            ),
            hide_parameters=True,
        )
        try:
            with engine.begin() as c:
                first = adopt(c, 1)
            check(first["references"] == 1, "bounded adoption first transaction")
            # A new connection resumes after the simulated operator interruption.
            with engine.begin() as c:
                second = adopt(c, 100)
            check(
                second["references"] == 2,
                "resumed adoption completes missing references",
            )
            with engine.begin() as c:
                check(not any(adopt(c).values()), "adoption retry is idempotent")
        finally:
            engine.dispose()
        project.backfill_verified = True
    passed(
        "026 real-scanner lifecycle, source citations, malware exclusion and scoped inspection"
    )


def run():
    with tempfile.TemporaryDirectory(prefix="xs026-provenance-") as temp:
        project = Project("provenance", secrets.token_hex(4), temp)
        try:
            project.demo("accounts", ok=True)
            exercise(project, inspection=inspection)
        finally:
            project.remove()
            print("Removed only harness-owned provenance project", flush=True)


if __name__ == "__main__":
    run()
