"023 database acceptance; only harness-owned disposable PostgreSQL targets."

from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

from alembic import command
from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate


def seed(cluster, *, document_state="staged", admitted=True):
    org, user, batch, occ, operation, document = [uuid4() for _ in range(6)]
    with cluster.admin() as c:
        c.execute(
            (
                "INSERT INTO app.organizations(id,name) VALUES(%s,'Synthetic "
                "validation org')"
            ),
            (org,),
        )
        c.execute(
            (
                "INSERT INTO app.users(id,email_display,email_key,display_nam"
                "e) VALUES(%s,%s,%s,'Synthetic owner')"
            ),
            (user, str(user) + "@example.test", str(user) + "@example.test"),
        )
        c.execute(
            (
                "INSERT INTO app.batches(id,organization_id,name,created_by) "
                "VALUES(%s,%s,'Synthetic batch',%s)"
            ),
            (batch, org, user),
        )
        c.execute(
            (
                "INSERT INTO app.ingestion_occurrences(id,organization_id,bat"
                "ch_id,intake_scope,idempotency_key,payload_fingerprint) VALU"
                "ES(%s,%s,%s,%s,'test',%s)"
            ),
            (occ, org, batch, "owner-batch:" + str(batch), "a" * 64),
        )
        if admitted:
            c.execute(
                (
                    "INSERT INTO app.intake_operations(id,organization_id,batch_i"
                    "d,intake_scope,idempotency_key,state,payload,payload_fingerp"
                    "rint,fingerprint_version,occurrence_id) VALUES(%s,%s,%s,%s,'"
                    "test','admitted','[]',%s,1,%s)"
                ),
                (operation, org, batch, "owner-batch:" + str(batch), "a" * 64, occ),
            )
        c.execute(
            (
                "INSERT INTO app.documents(id,organization_id,occurrence_id,s"
                "torage_key,filename,byte_count,content_hash,state,submitted_"
                "ordinal) VALUES(%s,%s,%s,%s,'notes.txt',4,%s,%s,0)"
            ),
            (
                document,
                org,
                occ,
                "owner-intake/v1/" + str(uuid4()) + "/" + str(document),
                "b" * 64,
                document_state,
            ),
        )
    return org, document


def run(cluster):
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)

    def call(sql, **params):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            return c.scalar(text(sql), params)

    try:
        with ThreadPoolExecutor(2) as pool:
            claims = list(
                pool.map(lambda _: call("SELECT app.claim_validation()"), range(2))
            )
        claim = next(x for x in claims if x)
        assert sum(x is not None for x in claims) == 1
        org, doc, token = (
            claim["organization_id"],
            claim["document_id"],
            claim["claim_token"],
        )
        params = dict(org=org, doc=doc, token=token)
        finish = (
            "SELECT app.finish_validation(CAST(:org AS uuid),CAST(:doc AS"
            " uuid),:token,:reason,:profile,:hash)"
        )
        assert not call(
            finish,
            **(params | {"org": str(uuid4())}),
            reason=None,
            profile="txt",
            hash="b" * 64,
        )
        assert not call(
            finish,
            **(params | {"token": token + 1}),
            reason=None,
            profile="txt",
            hash="b" * 64,
        )
        renew = (
            "SELECT app.renew_validation(CAST(:org AS uuid),CAST(:doc AS uuid),:token)"
        )
        assert call(renew, **params)
        assert not call(renew, **(params | {"org": str(uuid4())}))
        from sqlalchemy.exc import DBAPIError

        for reason, profile, digest, state in (
            (None, "txt", "c" * 64, "22023"),
            ("invalid_reason", None, None, "23514"),
        ):
            try:
                call(finish, **params, reason=reason, profile=profile, hash=digest)
            except DBAPIError as exc:
                assert exc.orig.sqlstate == state
            else:
                raise AssertionError("Invalid validation transition accepted")
        assert call(
            finish, **params, reason="scanner_unavailable", profile=None, hash=None
        )
        assert call("SELECT app.claim_validation()") is None
        with cluster.admin() as c:
            c.execute(
                (
                    "UPDATE app.document_validations SET next_attempt_at=now()-in"
                    "terval '1 second'"
                )
            )
        claim = call("SELECT app.claim_validation()")
        assert claim["claim_token"] == token + 1
        params["token"] = claim["claim_token"]
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                (org,),
            )
        assert not call(finish, **params, reason=None, profile="txt", hash="b" * 64)
        with cluster.admin() as c:
            c.execute(
                "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                (org,),
            )
            c.execute(
                (
                    "UPDATE app.document_validations SET lease_until=now()-interv"
                    "al '1 second'"
                )
            )
        assert not call(finish, **params, reason=None, profile="txt", hash="b" * 64)
        assert not call(renew, **params)
        claim = call("SELECT app.claim_validation()")
        params["token"] = claim["claim_token"]
        assert call(finish, **params, reason=None, profile="txt", hash="b" * 64)
        assert call("SELECT app.claim_validation()") is None
        assert not call(finish, **params, reason=None, profile="txt", hash="b" * 64)
        historical = [
            seed(cluster, document_state=state) for state in ("validated", "finalized")
        ]
        unadmitted = seed(cluster, admitted=False)
        assert call("SELECT app.claim_validation()") is None
        with cluster.admin() as admin:
            for (_, did), expected in zip(
                historical, ["validated", "finalized"], strict=True
            ):
                assert (
                    admin.execute(
                        "SELECT state FROM app.documents WHERE id=%s", (did,)
                    ).fetchone()[0]
                    == expected
                )
                assert (
                    admin.execute(
                        "SELECT count(*) FROM app.document_validations "
                        "WHERE document_id=%s",
                        (did,),
                    ).fetchone()[0]
                    == 0
                )
            assert (
                admin.execute(
                    "SELECT state FROM app.documents WHERE id=%s", (unadmitted[1],)
                ).fetchone()[0]
                == "staged"
            )
            for role in ("xs_auth", "xs_client", "xs_sync"):
                assert not admin.execute(
                    "SELECT has_function_privilege(%s,"
                    "'app.claim_validation()','EXECUTE')",
                    (role,),
                ).fetchone()[0]
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            assert c.scalar(text("SELECT count(*) FROM app.document_validations")) == 0
            assert not c.scalar(
                text(
                    (
                        "SELECT has_table_privilege(current_user,'app.document_valida"
                        "tions','UPDATE')"
                    )
                )
            )
            assert not c.scalar(
                text("SELECT pg_has_role(session_user,'xs_gate','MEMBER')")
            )
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT state FROM app.documents WHERE id=%s", (doc,)
                ).fetchone()[0]
                == "validated"
            )
            assert (
                c.execute(
                    (
                        "SELECT count(*) FROM app.audit_events WHERE event_type LIKE "
                        "'validation_%'"
                    )
                ).fetchone()[0]
                == 5
            )
        print(
            (
                "PASS validation concurrent claims, retries, organization/lea"
                "se/token fences, narrow grants and outcome audit"
            ),
            flush=True,
        )
    finally:
        engine.dispose()


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0008"})
        seed(cluster)
        migrate(cluster.target, "app", "app_0009")
        run(cluster)
        command.downgrade(configuration(cluster.target, "app"), "app_0008")
        migrate(cluster.target, "app")
        print("PASS populated 0008 upgrade/downgrade/re-upgrade catalog", flush=True)
    finally:
        cluster.close()
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url())
        seed(cluster)
        run(cluster)
        print("PASS fresh 0009 catalog", flush=True)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
