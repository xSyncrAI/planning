"""Normalization acceptance uses only harness-owned disposable PostgreSQL."""

import csv
import io
import json
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from alembic import command
from psycopg.errors import InsufficientPrivilege
from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.verify_validation import seed


def run(cluster):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from sqlalchemy.exc import OperationalError
    from src.database import DatabaseSettings
    from src.normalization_database import make_normalization_engine
    from src.structured_evidence import SCHEMAS, records

    with cluster.admin() as c:
        prior_cases = c.execute("SELECT count(*) FROM app.cases").fetchone()[0]
        assert c.execute(
            "SELECT has_column_privilege('xs_gate','app.intake_operations',"
            "'id','UPDATE')"
        ).fetchone()[0]

    settings = DatabaseSettings(
        url=cluster.target.url("app").render_as_string(hide_password=False),
        capability="app",
    )
    bounded = make_normalization_engine(settings)
    started = time.monotonic()
    try:
        with bounded.connect() as c:
            driver = c.connection.driver_connection
            driver.io_timeout = 0.05
            try:
                c.exec_driver_sql("SELECT pg_sleep(2)")
            except OperationalError:
                assert driver.closed
            else:
                raise AssertionError("client I/O deadline was not enforced")
        assert time.monotonic() - started < 1.5
        with bounded.connect() as c:
            assert c.scalar(text("SELECT 1")) == 1
            assert c.connection.driver_connection.deadline is None
        print("PASS bounded client database I/O and pool recovery", flush=True)
    finally:
        bounded.dispose()

    org, doc = seed(cluster, document_state="validated")
    with cluster.admin() as c:
        c.execute("SET ROLE xs_gate")
        try:
            c.execute(
                "UPDATE app.intake_operations SET id=id WHERE organization_id=%s",
                (org,),
            )
        except InsufficientPrivilege:
            pass
        else:
            raise AssertionError("row-lock grant permitted mutation")
    seed(cluster, document_state="validated", admitted=False)
    seed(cluster, document_state="validated")  # No attestation: never eligible.
    with cluster.admin() as c:
        c.execute(
            "INSERT INTO app.document_validations(document_id,organization_id,"
            "state,detected_profile,validated_hash) "
            "VALUES(%s,%s,'succeeded','csv',%s)",
            (doc, org, "b" * 64),
        )
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)

    def call(sql, **args):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            return c.scalar(text(sql), args)

    params = dict(org=org, doc=doc, token=1)
    signature = "CAST(:org AS uuid),CAST(:doc AS uuid),:token"
    descriptor = "SELECT app.normalization_descriptor(" + signature + ")"
    try:
        with ThreadPoolExecutor(2) as pool:
            claims = list(
                pool.map(lambda _: call("SELECT app.claim_normalization()"), range(2))
            )
        assert sum(x is not None for x in claims) == 1
        assert call(descriptor, **params)["document_id"] == str(doc)
        assert call(descriptor, **dict(params, org=uuid4())) is None
        assert call(descriptor, **dict(params, token=2)) is None
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.document_normalizations SET "
                "lease_until=clock_timestamp()-interval '1 second' "
                "WHERE document_id=%s",
                (doc,),
            )
        assert call(descriptor, **params) is None
        replacement = call("SELECT app.claim_normalization()")
        assert replacement["claim_token"] == 2
        assert not call("SELECT app.renew_normalization(" + signature + ")", **params)
        params["token"] = 2
        assert call("SELECT app.renew_normalization(" + signature + ")", **params)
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
            "SELECT app.fail_normalization(" + signature + ",'dependency_unavailable')",
            **params,
        )
        assert call("SELECT app.claim_normalization()") is None
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.document_normalizations SET "
                "next_attempt_at=clock_timestamp() WHERE document_id=%s",
                (doc,),
            )
        params["token"] = call("SELECT app.claim_normalization()")["claim_token"]
        data = (
            b"supplier_id,supplier_name,email_domain,remit_to_address\r\n"
            b"S1,Synthetic,,\r\n"
        )
        output = list(records(data, "csv"))

        def publish(items):
            with engine.begin() as c:
                c.exec_driver_sql("SET LOCAL ROLE xs_app")
                c.exec_driver_sql(
                    "CREATE TEMP TABLE normalization_output(ordinal "
                    "integer,payload jsonb) ON COMMIT DROP"
                )
                c.exec_driver_sql(
                    "GRANT SELECT ON pg_temp.normalization_output TO xs_gate"
                )
                for i, item in enumerate(items):
                    c.execute(
                        text(
                            "INSERT INTO pg_temp.normalization_output "
                            "VALUES(:i,CAST(:p AS jsonb))"
                        ),
                        dict(i=i, p=json.dumps(item)),
                    )
                return c.scalar(
                    text("SELECT app.publish_normalization(" + signature + ")"), params
                )

        # A later invalid row must roll back earlier source/typed/reference writes.
        invalid = dict(output[0], record=3, group="row:3", values={"id": "forged"})
        try:
            publish([*output, invalid])
        except Exception as exc:
            assert getattr(exc.orig, "sqlstate", None) == "22023"
        else:
            raise AssertionError("invalid publication was accepted")
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT count(*) FROM app.source_records WHERE document_id=%s",
                    (doc,),
                ).fetchone()[0]
                == 0
            )
            assert (
                c.execute(
                    "SELECT count(*) FROM app.supplier_versions "
                    "WHERE organization_id=%s",
                    (org,),
                ).fetchone()[0]
                == 0
            )
        assert publish(output)
        assert not publish(output)
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT count(*) FROM app.source_records WHERE document_id=%s",
                    (doc,),
                ).fetchone()[0]
                == 1
            )
            assert c.execute(
                "SELECT supplier_id,supplier_name FROM app.supplier_versions "
                "WHERE organization_id=%s",
                (org,),
            ).fetchone() == ("S1", "Synthetic")
            assert (
                c.execute(
                    "SELECT count(*) FROM app.normalization_references "
                    "WHERE document_id=%s",
                    (doc,),
                ).fetchone()[0]
                == 4
            )
            assert c.execute(
                "SELECT state,record_count FROM app.document_normalizations "
                "WHERE document_id=%s",
                (doc,),
            ).fetchone() == ("succeeded", 1)
            assert (
                c.execute("SELECT count(*) FROM app.cases").fetchone()[0] == prior_cases
            )
            for role in ("xs_auth", "xs_client", "xs_sync"):
                assert not c.execute(
                    "SELECT "
                    "has_function_privilege(%s,'app.publish_normalization(uuid,uuid,bigint)','EXECUTE')",
                    (role,),
                ).fetchone()[0]
        assert call("SELECT app.claim_normalization()") is None
        invoice = dict(
            source_invoice_record_id="INV-source",
            invoice_number="INV-1",
            line_number="1",
            quantity="40.0000",
            unit_price="1.0000",
        )
        examples = {
            "invoice": [
                invoice,
                dict(invoice, line_number="2", quantity="40.0001"),
                dict(line_number="3", quantity="9"),
            ],
            "po": [
                dict(
                    po_number="PO-1",
                    supplier_id="S1",
                    currency="USD",
                    po_line_number="1",
                    item_code="IT1",
                    ordered_quantity="20",
                    unit="EA",
                    unit_price="1",
                )
            ],
            "receipt": [
                dict(
                    receipt_id="R1",
                    receipt_line_id="1",
                    supplier_id="S1",
                    po_number="PO-1",
                    po_line_number="1",
                    item_code="IT1",
                    received_quantity="20",
                    unit="EA",
                )
            ],
            "email": None,
        }
        for kind, source_rows in examples.items():
            org2, doc2 = seed(cluster, document_state="validated")
            profile = "eml" if kind == "email" else "csv"
            with cluster.admin() as c:
                c.execute(
                    "INSERT INTO "
                    "app.document_validations(document_id,organization_id,state,detected_profile,validated_hash)"
                    " VALUES(%s,%s,'succeeded',%s,%s)",
                    (doc2, org2, profile, "b" * 64),
                )
            claim = call("SELECT app.claim_normalization()")
            assert claim["document_id"] == str(doc2)
            params.update(org=org2, doc=doc2, token=claim["claim_token"])
            if kind == "email":
                body = (
                    b"From: demo@example.test\r\n"
                    b"Date: Sun, 08 Nov 2026 09:00:00 -0500\r\n"
                    b"Subject: one\r\nsubject: two\r\n"
                    b"Content-Type: text/plain; charset=utf-8\r\n\r\n"
                    b"Context\r\nonly"
                )
            else:
                stream = io.StringIO(newline="")
                writer = csv.DictWriter(stream, fieldnames=SCHEMAS[kind])
                writer.writeheader()
                for row in source_rows:
                    writer.writerow(row)
                body = stream.getvalue().encode()
            assert publish(list(records(body, profile)))
            assert not publish(list(records(body, profile)))
            with cluster.admin() as c:
                if kind == "invoice":
                    assert c.execute(
                        "SELECT tax FROM app.normalized_invoice_headers"
                        " WHERE organization_id=%s",
                        (org2,),
                    ).fetchone() == (None,)
                    assert [
                        r[0]
                        for r in c.execute(
                            "SELECT quantity FROM "
                            "app.normalized_invoice_lines WHERE "
                            "organization_id=%s ORDER BY line_number",
                            (org2,),
                        ).fetchall()
                    ] == [40, None]
                    assert c.execute(
                        "SELECT fields_raw->>'quantity' FROM "
                        "app.normalization_unmapped_rows WHERE "
                        "organization_id=%s",
                        (org2,),
                    ).fetchone() == ("9",)
                if kind == "po":
                    assert c.execute(
                        "SELECT ordered_quantity FROM "
                        "app.purchase_order_line_versions WHERE "
                        "organization_id=%s",
                        (org2,),
                    ).fetchone() == (20,)
                if kind == "receipt":
                    assert c.execute(
                        "SELECT received_quantity FROM "
                        "app.receipt_line_versions WHERE "
                        "organization_id=%s",
                        (org2,),
                    ).fetchone() == (20,)
                if kind == "email":
                    assert c.execute(
                        "SELECT subject_raw,body_canonical FROM "
                        "app.email_versions WHERE organization_id=%s",
                        (org2,),
                    ).fetchone() == (None, "Context\nonly")
                    assert c.execute(
                        "SELECT sender_address FROM "
                        "app.normalization_email_metadata WHERE "
                        "organization_id=%s",
                        (org2,),
                    ).fetchone() == ("demo@example.test",)
                    assert c.execute(
                        "SELECT count(*) FROM "
                        "app.normalization_references WHERE "
                        "organization_id=%s AND "
                        "location->>'header_name'='Subject'",
                        (org2,),
                    ).fetchone() == (0,)
                assert c.execute("SELECT count(*) FROM app.cases").fetchone() == (
                    prior_cases,
                )
        print(
            "PASS every typed adapter, unmapped rows, exact values and "
            "email references",
            flush=True,
        )
        print(
            "PASS normalization claim/lease/tenant/fence/retry and atomic publication",
            flush=True,
        )
    finally:
        engine.dispose()


def schema_checks(cluster, preserved):
    with cluster.admin() as c:
        for org, doc in preserved:
            assert (
                c.execute(
                    "SELECT organization_id FROM app.documents WHERE id=%s", (doc,)
                ).fetchone()[0]
                == org
            )
        for table in (
            "document_normalizations",
            "normalization_sources",
            "normalization_unmapped_rows",
            "normalized_invoice_headers",
            "normalized_invoice_lines",
            "normalization_email_metadata",
            "normalization_references",
        ):
            row = c.execute(
                "SELECT relrowsecurity,relforcerowsecurity FROM pg_class "
                "WHERE oid=%s::regclass",
                ("app." + table,),
            ).fetchone()
            assert row == (True, True)
            assert not c.execute(
                "SELECT has_table_privilege('xs_app',%s,'INSERT') OR "
                "has_table_privilege('xs_app',%s,'UPDATE')",
                ("app." + table, "app." + table),
            ).fetchone()[0]
        assert c.execute("SELECT count(*) FROM app.cases").fetchone()[0] == 0
    print(
        "PASS normalization schema, tenant policies, narrow grants "
        "and evidence preservation",
        flush=True,
    )


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0009"})
        preserved = [
            seed(cluster, document_state=s) for s in ("staged", "validated", "failed")
        ]
        with cluster.admin() as c:
            org, doc = preserved[1]
            source = uuid4()
            c.execute(
                "INSERT INTO app.source_records(id,organization_id,document_id,"
                "record_kind,source_record_id,schema_version) "
                "VALUES(%s,%s,%s,'supplier','preserved','legacy')",
                (source, org, doc),
            )
            c.execute(
                "INSERT INTO app.document_validations(document_id,organization_id,"
                "state,detected_profile,validated_hash) "
                "VALUES(%s,%s,'succeeded','csv',%s)",
                (doc, org, "b" * 64),
            )
            prior_source = c.execute(
                "SELECT to_jsonb(s) FROM app.source_records s WHERE id=%s", (source,)
            ).fetchone()[0]
            prior_validation = c.execute(
                "SELECT to_jsonb(v) FROM app.document_validations v "
                "WHERE document_id=%s",
                (doc,),
            ).fetchone()[0]
            c.execute(
                "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                (org,),
            )
        migrate(cluster.target, "app", "app_0010")
        schema_checks(cluster, preserved)
        run(cluster)
        guard = configuration(cluster.target, "app")
        guard.attributes["disposable_token"] = "wrong-token"
        try:
            command.downgrade(guard, "app_0009")
        except ValueError as exc:
            assert "harness-owned" in str(exc)
        else:
            raise AssertionError("unguarded normalization downgrade")
        with cluster.admin() as c:
            owned = c.execute(
                "SELECT h.organization_id,h.source_record_id,o.batch_id "
                "FROM app.normalized_invoice_headers h JOIN app.source_records s "
                "ON s.id=h.source_record_id JOIN app.documents d ON d.id=s.document_id "
                "JOIN app.ingestion_occurrences o ON o.id=d.occurrence_id LIMIT 1"
            ).fetchone()
            case = uuid4()
            c.execute(
                "INSERT INTO app.cases(id,organization_id,source_record_id,batch_id,"
                "business_pack_id,pack_version) "
                "VALUES(%s,%s,%s,%s,'procure_to_pay','v1')",
                (case, *owned),
            )
        try:
            command.downgrade(configuration(cluster.target, "app"), "app_0009")
        except Exception as exc:
            assert getattr(getattr(exc, "orig", None), "sqlstate", None) == "23503"
        else:
            raise AssertionError("downgrade removed a downstream-referenced source")
        with cluster.admin() as c:
            assert c.execute(
                "SELECT count(*) FROM app.cases WHERE id=%s", (case,)
            ).fetchone() == (1,)
            assert not c.execute(
                "SELECT has_table_privilege('xs_gate','app.source_records','DELETE')"
            ).fetchone()[0]
            assert c.execute(
                "SELECT bool_and(tgenabled='O') FROM pg_trigger "
                "WHERE tgname LIKE 'immutable_source_%%'"
            ).fetchone()[0]
            c.execute("DELETE FROM app.cases WHERE id=%s", (case,))
        print(
            "PASS downgrade provenance guard and atomic downstream-reference refusal",
            flush=True,
        )
        # Downgrade must not leave revision-generated legacy-table source rows
        # that would prevent re-normalization after re-upgrade.
        command.downgrade(configuration(cluster.target, "app"), "app_0009")
        with cluster.admin() as c:
            assert (
                c.execute("SELECT count(*) FROM app.source_records").fetchone()[0] == 1
            )
            assert (
                c.execute("SELECT count(*) FROM app.supplier_versions").fetchone()[0]
                == 0
            )
        migrate(cluster.target, "app")
        schema_checks(cluster, preserved)
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT to_jsonb(s) FROM app.source_records s WHERE id=%s",
                    (source,),
                ).fetchone()[0]
                == prior_source
            )
            assert (
                c.execute(
                    "SELECT to_jsonb(v) FROM app.document_validations v "
                    "WHERE document_id=%s",
                    (doc,),
                ).fetchone()[0]
                == prior_validation
            )
        print(
            "PASS populated app_0009 upgrade/downgrade/re-upgrade catalog", flush=True
        )
    finally:
        cluster.close()
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url())
        schema_checks(cluster, [])
        run(cluster)
        print("PASS fresh app_0010 catalog", flush=True)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
