"""072 preparation persistence checks; only harness-owned disposable targets."""

import copy
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from alembic import command
from psycopg.errors import InsufficientPrivilege, ObjectNotInPrerequisiteState
from sqlalchemy import create_engine, text
from sqlalchemy.exc import DataError, ProgrammingError

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.verify_validation import seed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from src.contracts.business_transport import fingerprint  # noqa: E402


def run(cluster):
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)

    def call(sql, **params):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.exec_driver_sql("SET LOCAL statement_timeout='5s'")
            return c.scalar(text(sql), params)

    def pdf(*, admitted=True, hash_value="b" * 64):
        org, doc = seed(cluster, document_state="validated", admitted=admitted)
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO app.document_validations(document_id,organization_id,"
                "state,detected_profile,validated_hash) "
                "VALUES(%s,%s,'succeeded','pdf',%s)",
                (doc, org, hash_value),
            )
        return org, doc

    sig = "CAST(:org AS uuid),CAST(:doc AS uuid),:token"
    descriptor = "SELECT app.pdf_preparation_descriptor(" + sig + ")"
    publish = (
        "SELECT app.publish_pdf_preparation("
        + sig
        + ",CAST(:payload AS jsonb),:digest)"
    )
    try:
        pdf(admitted=False)
        pdf(hash_value="c" * 64)
        assert call("SELECT app.claim_pdf_preparation()") is None
        org, doc = pdf()
        with ThreadPoolExecutor(2) as pool:
            claims = list(
                pool.map(lambda _: call("SELECT app.claim_pdf_preparation()"), range(2))
            )
        assert sum(c is not None for c in claims) == 1
        claim = next(c for c in claims if c)
        params = dict(org=org, doc=doc, token=claim["claim_token"])
        assert call(descriptor, **params)["document_id"] == str(doc)
        assert call(descriptor, **dict(params, org=uuid4())) is None
        assert call(descriptor, **dict(params, token=99)) is None
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.pdf_preparation_work SET "
                "lease_until=clock_timestamp()-interval '1 "
                "second' WHERE document_id=%s",
                (doc,),
            )
        replacement = call("SELECT app.claim_pdf_preparation()")
        assert replacement["preparation_id"] == claim["preparation_id"]
        assert replacement["claim_token"] == 2
        assert not call("SELECT app.renew_pdf_preparation(" + sig + ")", **params)
        params["token"] = 2
        assert call("SELECT app.renew_pdf_preparation(" + sig + ")", **params)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                (org,),
            )
        assert call(descriptor, **params) is None
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                (org,),
            )
        assert call(
            "SELECT app.fail_pdf_preparation(" + sig + ",'dependency_unavailable')",
            **params,
        )
        assert call("SELECT app.claim_pdf_preparation()") is None
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.pdf_preparation_work SET "
                "next_attempt_at=clock_timestamp()-interval '1 "
                "second' WHERE document_id=%s",
                (doc,),
            )
        current = call("SELECT app.claim_pdf_preparation()")
        params["token"] = current["claim_token"]
        candidate = json.loads(
            (ROOT / "backend/contracts/candidates/pdf-v4-1/submission.json").read_text()
        )
        payload = candidate["documents"][-1]["preparation"]
        values = dict(payload=json.dumps(payload), digest=fingerprint(payload))
        assert not call(publish, **dict(params, token=1), **values)
        malformed = copy.deepcopy(payload)
        malformed["field_paths"].append("lines.5.quantity")
        try:
            call(
                publish,
                **params,
                payload=json.dumps(malformed),
                digest=fingerprint(malformed),
            )
        except (DataError, ProgrammingError):
            pass
        else:
            raise AssertionError("malformed technical lines were accepted")
        with cluster.admin() as c:
            assert (
                c.execute("SELECT count(*) FROM app.pdf_preparations").fetchone()[0]
                == 0
            )
            assert (
                c.execute(
                    "SELECT count(*) FROM app.source_records WHERE document_id=%s",
                    (doc,),
                ).fetchone()[0]
                == 0
            )
        # Publication must recheck its lease after waiting for security locks.
        with cluster.admin() as blocker:
            blocker.execute(
                "UPDATE app.pdf_preparation_work SET "
                "lease_until=clock_timestamp()+interval '0.25 "
                "seconds' WHERE document_id=%s",
                (doc,),
            )
            blocker.execute("BEGIN")
            blocker.execute(
                "SELECT document_id FROM app.document_validations "
                "WHERE document_id=%s FOR UPDATE",
                (doc,),
            )
            with ThreadPoolExecutor(1) as pool:
                pending = pool.submit(call, publish, **params, **values)
                time.sleep(0.4)
                blocker.execute("COMMIT")
                assert pending.result() is False
        current = call("SELECT app.claim_pdf_preparation()")
        params["token"] = current["claim_token"]
        assert call(publish, **params, **values)
        assert not call(publish, **params, **values)
        assert call("SELECT app.claim_pdf_preparation()") is None
        with cluster.admin() as c:
            record = c.execute(
                "SELECT id,source_record_id,payload FROM "
                "app.pdf_preparations WHERE document_id=%s",
                (doc,),
            ).fetchone()
            assert str(record[0]) == claim["preparation_id"] and record[2] == payload
            assert (
                c.execute(
                    "SELECT count(*) FROM "
                    "app.pdf_preparation_lines WHERE preparation_id=%s",
                    (record[0],),
                ).fetchone()[0]
                == payload["line_count"]
            )
            assert c.execute("SELECT count(*) FROM app.cases").fetchone()[0] == 0
            assert (
                c.execute("SELECT count(*) FROM app.pdf_interpretations").fetchone()[0]
                == 0
            )
        assert call("SELECT count(*) FROM app.pdf_preparations") == 0
        for table in (
            "pdf_preparations",
            "pdf_preparation_work",
            "pdf_interpretations",
        ):
            with cluster.admin() as c:
                c.execute("SET ROLE xs_app")
                try:
                    c.execute("DELETE FROM app." + table)
                except InsufficientPrivilege:
                    pass
                else:
                    raise AssertionError("runtime could mutate " + table)
        with cluster.admin() as c:
            try:
                c.execute("UPDATE app.pdf_preparations SET payload=payload")
            except ObjectNotInPrerequisiteState:
                pass
            else:
                raise AssertionError("immutable preparation could be rewritten")
        print(
            "PASS PDF metadata authority, concurrent/reclaimed "
            "leases, backoff, post-lock fencing, atomic immutable "
            "anchors and runtime-role isolation",
            flush=True,
        )
    finally:
        engine.dispose()


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0021"})
        migrate(cluster.target, "app")
        command.downgrade(configuration(cluster.target, "app"), "app_0021")
        migrate(cluster.target, "app")
        run(cluster)
        try:
            command.downgrade(configuration(cluster.target, "app"), "app_0021")
        except ValueError as exc:
            assert "history must be retained" in str(exc)
        else:
            raise AssertionError("populated PDF downgrade unexpectedly succeeded")
        print(
            "PASS explicit upgrade, empty rollback/re-upgrade, "
            "retained history and catalog parity",
            flush=True,
        )
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
