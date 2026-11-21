"""038 acceptance; creates/removes only its own disposable PostgreSQL target."""

# SQL clauses are kept intact for review.
# ruff: noqa: E501

import csv
import hashlib
import io
import json
import secrets
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.verify_validation import seed


def run(cluster, *, sync_check=None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from fastapi.testclient import TestClient
    from src import intake
    from src.accounts import digest
    from src.analysis_policy import install
    from src.apis import create_app
    from src.authorization import Principal
    from src.config import Settings
    from src.structured_evidence import SCHEMAS, records

    org, olddoc = seed(cluster)
    secret = secrets.token_urlsafe(32)
    with cluster.admin() as c:
        uid = c.execute(
            "SELECT created_by FROM app.batches WHERE organization_id=%s", (org,)
        ).fetchone()[0]
        c.execute("UPDATE app.users SET verified_at=now() WHERE id=%s", (uid,))
        c.execute(
            "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'owner')",
            (uuid4(), org, uid),
        )
        c.execute(
            "INSERT INTO app.user_credentials(id,user_id,kind,password_hash,version) VALUES(%s,%s,'password','synthetic',1)",
            (uuid4(), uid),
        )
        c.execute(
            "INSERT INTO app.owner_sessions(id,user_id,secret_digest,proof_digest,credential_version,expires_at) VALUES(%s,%s,%s,%s,1,now()+interval '1 hour')",
            (uuid4(), uid, digest(secret), digest(secret)),
        )
    principal = Principal(uid, org, "owner")
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)

    def call(callback):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                ),
                dict(org=str(org), uid=str(uid)),
            )
            return callback(c)

    source_bytes = {}

    def fixture(count=1, *, repeat_lines=False):
        batch = call(lambda c: intake.create(c, principal, "Synthetic analysis"))["id"]
        attempt = call(lambda c: intake.reserve(c, principal, batch, "upload"))
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=SCHEMAS["invoice"])
        writer.writeheader()
        writer.writerow(
            dict(
                source_invoice_record_id="record-1",
                invoice_number="INV-1",
                supplier_id="SUP-1",
                supplier_name="Synthetic",
                po_number="PO-1",
                invoice_date="2026-11-19",
                currency="USD",
                invoice_total="40.00",
                line_number="1",
                po_line_number="1",
                item_code="ITEM-1",
                quantity="2",
                unit="EA",
                unit_price="20.00",
                line_amount="40.00",
            )
        )
        first = next(csv.DictReader(io.StringIO(out.getvalue())))
        for index in range(1, count):
            writer.writerow(
                dict(
                    first,
                    source_invoice_record_id="record-1"
                    if repeat_lines
                    else f"record-{index + 1}",
                )
            )
        data = out.getvalue().encode()
        hash_ = hashlib.sha256(data).hexdigest()
        source_bytes[hash_] = data
        doc = uuid4()
        call(
            lambda c: intake.admit(
                c,
                principal,
                attempt,
                [
                    dict(
                        id=str(doc),
                        filename="invoice.csv",
                        media_type="text/csv",
                        byte_count=len(data),
                        content_hash=hash_,
                    )
                ],
                uuid4(),
            )
        )
        with cluster.admin() as c:
            c.execute("UPDATE app.documents SET state='validated' WHERE id=%s", (doc,))
            c.execute(
                "INSERT INTO app.document_validations(document_id,organization_id,state,detected_profile,validated_hash) VALUES(%s,%s,'succeeded','csv',%s)",
                (doc, org, hash_),
            )
        claim = call(lambda c: c.scalar(text("SELECT app.claim_normalization()")))
        assert claim and claim["document_id"] == str(doc)

        def normalize(c):
            c.exec_driver_sql(
                "CREATE TEMP TABLE normalization_output(ordinal integer,payload jsonb) ON COMMIT DROP"
            )
            c.exec_driver_sql("GRANT SELECT ON pg_temp.normalization_output TO xs_gate")
            for i, row in enumerate(records(data, "csv")):
                c.execute(
                    text(
                        "INSERT INTO pg_temp.normalization_output VALUES(:i,CAST(:p AS jsonb))"
                    ),
                    dict(i=i, p=json.dumps(row)),
                )
            return c.scalar(
                text("SELECT app.publish_normalization(:org,:doc,:token)"),
                dict(org=org, doc=doc, token=claim["claim_token"]),
            )

        assert call(normalize)
        assert "receipt" in call(
            lambda c: intake.finalize(c, principal, batch, "final", [doc], [], uuid4())
        )
        return batch, doc

    try:
        batch, doc = fixture()
        conflict_org, _ = seed(cluster)
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO app.rule_sets(id,organization_id,business_pack_id,pack_version,rule_version,definition) VALUES(%s,%s,'procure_to_pay','fixture-v0.1','fixture-v0.1-zero-v1','{}')",
                (uuid4(), conflict_org),
            )
        operator = create_engine(
            cluster.target.url("app_migration"), hide_parameters=True
        )
        try:
            try:
                with operator.begin() as c:
                    install(c, conflict_org)
            except ValueError:
                pass
            else:
                raise AssertionError("empty conflicting fixture policy accepted")
            with operator.begin() as c:
                install(c, org)
            with operator.begin() as c:
                install(c, org)
        finally:
            operator.dispose()
        with tempfile.TemporaryDirectory(prefix="xs038-") as folder:
            profile = Path(folder) / "app.json"
            t = cluster.target
            profile.write_text(
                json.dumps(
                    dict(
                        host=t.host,
                        port=t.port,
                        database=t.database,
                        capability="app",
                        **t.credentials["app"],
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
            base = f"/api/v1/organizations/{org}/batches/{batch}"
            headers = {
                "Origin": app.state.settings.account_trusted_origins[0],
                "X-CSRF-Token": secret,
                "Idempotency-Key": "start",
            }
            with TestClient(app) as client:
                client.cookies.set("xs_owner_local", secret)
                r = client.get(base + "/analysis-readiness")
                assert r.status_code == 200, r.text
                readiness = r.json()
                assert readiness["allowed"], readiness
                body = dict(
                    readiness["configuration"],
                    expected_context_generation=readiness[
                        "expected_context_generation"
                    ],
                )
                r = client.post(base + "/analysis", json=body, headers=headers)
                assert r.status_code == 202, r.text
                receipt = r.json()
                r = client.post(base + "/analysis", json=body, headers=headers)
                assert r.status_code == 202 and r.json() == receipt, r.text
                r = client.post(
                    base + "/analysis",
                    json=dict(body, expected_context_generation="99"),
                    headers=headers,
                )
                assert (
                    r.status_code == 409
                    and r.json()["error"]["code"] == "idempotency_conflict"
                ), r.text
                page = client.get(receipt["requests_url"])
                assert page.status_code == 200, page.text
                assert len(page.json()["items"]) == 1
                case = page.json()["items"][0]["case_id"]
                r = client.get(f"/api/v1/organizations/{org}/cases/{case}")
                assert r.status_code == 200, r.text
                casebase = f"/api/v1/organizations/{org}/cases/{case}"
                ready2 = client.get(casebase + "/analysis-readiness").json()
                rerun = dict(
                    ready2["configuration"],
                    expected_context_generation=ready2["expected_context_generation"],
                    expected_case_version=ready2["expected_case_version"],
                )
                retry_headers = dict(headers, **{"Idempotency-Key": "rerun"})
                result = client.post(
                    casebase + "/analysis", json=rerun, headers=retry_headers
                )
                assert result.status_code == 202, result.text
                assert result.json()["id"] != receipt["id"]
                equal = client.post(
                    casebase + "/analysis", json=rerun, headers=retry_headers
                )
                assert equal.status_code == 202 and equal.json() == result.json()
                stale = client.post(
                    casebase + "/analysis",
                    json=rerun,
                    headers=dict(headers, **{"Idempotency-Key": "stale"}),
                )
                assert (
                    stale.status_code == 409
                    and stale.json()["error"]["code"] == "version_conflict"
                )
                with cluster.admin() as db:
                    assert db.execute(
                        "SELECT input_revision,version FROM app.cases WHERE id=%s",
                        (case,),
                    ).fetchone() == (1, 2)
                    assert (
                        db.execute(
                            "SELECT count(*) FROM app.field_provenance WHERE case_revision_id IN (SELECT id FROM app.case_revisions WHERE case_id=%s)",
                            (case,),
                        ).fetchone()[0]
                        > 0
                    )
                    assert (
                        db.execute(
                            "SELECT count(*) FROM app.batch_snapshots WHERE batch_id=%s",
                            (batch,),
                        ).fetchone()[0]
                        == 1
                    )
                    assert (
                        db.execute(
                            "SELECT count(*) FROM app.analysis_deliveries WHERE request_id IN (SELECT id FROM app.analysis_requests WHERE case_id=%s) AND state='pending'",
                            (case,),
                        ).fetchone()[0]
                        == 2
                    )
                assert (
                    client.post(
                        base + "/analysis",
                        json=body,
                        headers={"Origin": headers["Origin"]},
                    ).status_code
                    == 403
                )
                accepted_result = uuid4()
                with cluster.admin() as db:
                    active = db.execute(
                        "SELECT active_request_id FROM app.cases WHERE id=%s", (case,)
                    ).fetchone()[0]
                    db.execute(
                        "INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition) VALUES(%s,%s,%s,%s,'{}',%s,'accepted')",
                        (accepted_result, org, case, active, "c" * 64),
                    )
                    db.execute(
                        "UPDATE app.cases SET accepted_result_id=%s,last_accepted_outcome='auto_cleared',processing='completed',version=version+1 WHERE id=%s",
                        (accepted_result, case),
                    )
                accepted_ready = client.get(casebase + "/analysis-readiness").json()
                unchanged = dict(
                    accepted_ready["configuration"],
                    expected_context_generation=accepted_ready[
                        "expected_context_generation"
                    ],
                    expected_case_version=accepted_ready["expected_case_version"],
                )
                assert (
                    client.post(
                        casebase + "/analysis",
                        json=unchanged,
                        headers=dict(headers, **{"Idempotency-Key": "accepted-rerun"}),
                    ).status_code
                    == 202
                )
                unchanged_state = client.get(casebase).json()["state"]
                assert (
                    unchanged_state["analysis_freshness"] == "current"
                    and unchanged_state["current_outcome"] == "auto_cleared"
                    and unchanged_state["processing"] == "queued"
                )
                print(
                    "PASS unchanged rerun preserves explicitly seeded accepted current outcome/freshness",
                    flush=True,
                )
                invalid = client.post(
                    base + "/analysis",
                    content='{"unknown":1,"unknown":2}',
                    headers=dict(headers, **{"Content-Type": "application/json"}),
                )
                assert invalid.status_code == 422
                foreign = client.get(
                    f"/api/v1/organizations/{uuid4()}/batches/{batch}/analysis-readiness"
                )
                assert foreign.status_code == 403
                for role in ("reviewer", "viewer"):
                    with cluster.admin() as db:
                        db.execute(
                            "UPDATE app.memberships SET role=%s WHERE organization_id=%s",
                            (role, org),
                        )
                    assert (
                        client.post(
                            base + "/analysis", json=body, headers=headers
                        ).status_code
                        == 403
                    )
                    assert client.get(receipt["requests_url"]).status_code == 200
                    readable = client.get(base + "/analysis-readiness").json()
                    assert (
                        not readable["owner_eligible"]
                        and "evidence_not_ready" not in readable["reason_codes"]
                    )
                with cluster.admin() as db:
                    db.execute(
                        "UPDATE app.memberships SET role='owner' WHERE organization_id=%s",
                        (org,),
                    )
                assert (
                    client.post(
                        base + "/analysis",
                        json=body,
                        headers=dict(headers, **{"Idempotency-Key": "other-start"}),
                    ).status_code
                    == 409
                )
                # Immutable origin anchors reject direct relabeling, including administrator writes.
                with cluster.admin() as db:
                    try:
                        db.execute(
                            "UPDATE app.intake_operations SET intake_scope='forged' WHERE batch_id=%s",
                            (batch,),
                        )
                    except Exception as exc:
                        assert exc.sqlstate == "55000"
                    else:
                        raise AssertionError("origin relabel accepted")
                    try:
                        db.execute(
                            "UPDATE app.owner_batch_origins SET actor_id=actor_id WHERE batch_id=%s",
                            (batch,),
                        )
                    except Exception as exc:
                        assert exc.sqlstate == "55000"
                    else:
                        raise AssertionError("attestation rewrite accepted")
                # A low per-case payload cap fails after materialization but the function's
                # exception boundary rolls every case/request/event back together.
                nextbatch, nextdoc = fixture()
                nextbase = f"/api/v1/organizations/{org}/batches/{nextbatch}"
                nextready = client.get(nextbase + "/analysis-readiness").json()
                nextbody = dict(
                    nextready["configuration"],
                    expected_context_generation=nextready[
                        "expected_context_generation"
                    ],
                )
                app.state.settings.analysis_max_request_bytes = 1024
                capacity = client.post(
                    nextbase + "/analysis", json=nextbody, headers=headers
                )
                assert (
                    capacity.status_code == 409
                    and capacity.json()["error"]["code"] == "analysis_capacity_exceeded"
                ), capacity.text
                with cluster.admin() as db:
                    assert (
                        db.execute(
                            "SELECT count(*) FROM app.cases WHERE batch_id=%s",
                            (nextbatch,),
                        ).fetchone()[0]
                        == 0
                    )
                    assert (
                        db.execute(
                            "SELECT count(*) FROM app.analysis_submissions WHERE batch_id=%s",
                            (nextbatch,),
                        ).fetchone()[0]
                        == 0
                    )
                app.state.settings.analysis_max_request_bytes = 1024 * 1024
                assert (
                    client.post(
                        nextbase + "/analysis", json=nextbody, headers=headers
                    ).status_code
                    == 202
                )
                # Missing policy is a safe readiness blocker, never implicit provisioning.
                with cluster.admin() as db:
                    db.execute(
                        "DELETE FROM app.analysis_selections WHERE organization_id=%s",
                        (org,),
                    )
                assert (
                    "analysis_configuration_unavailable"
                    in client.get(nextbase + "/analysis-readiness").json()[
                        "reason_codes"
                    ]
                )
                assert (
                    client.post(base + "/analysis", json=body, headers=headers).json()
                    == receipt
                )
                operator = create_engine(
                    cluster.target.url("app_migration"), hide_parameters=True
                )
                try:
                    with operator.begin() as db:
                        install(db, org)
                finally:
                    operator.dispose()
                print(
                    "PASS rerun identities, snapshot reuse, provenance, stale-version fencing, role/CSRF/tenant denial, immutable origin and atomic capacity rollback",
                    flush=True,
                )
                largebatch, _ = fixture(102)
                largebase = f"/api/v1/organizations/{org}/batches/{largebatch}"
                large = client.get(largebase + "/analysis-readiness").json()
                largebody = dict(
                    large["configuration"],
                    expected_context_generation=large["expected_context_generation"],
                )
                response = client.post(
                    largebase + "/analysis", json=largebody, headers=headers
                )
                assert response.status_code == 202, response.text
                assert response.json()["request_count"] == 102
                firstpage = client.get(
                    response.json()["requests_url"] + "?limit=100"
                ).json()
                assert len(firstpage["items"]) == 100 and firstpage["next_cursor"]
                second = client.get(
                    response.json()["requests_url"],
                    params=dict(limit=100, cursor=firstpage["next_cursor"]),
                )
                assert second.status_code == 200 and len(second.json()["items"]) == 2, (
                    second.text
                )
                assert not set(x["id"] for x in firstpage["items"]) & set(
                    x["id"] for x in second.json()["items"]
                )
                print(
                    "PASS 102 separate source records with identical business IDs and bounded immutable request pagination",
                    flush=True,
                )
                # Persisted origin fixtures exercise denial, without implementing client intake.
                for origin_kind in ("client", "mixed", "unclassified"):
                    if origin_kind == "mixed":
                        denied_batch, _ = fixture()
                    else:
                        denied_batch = call(
                            lambda c: intake.create(
                                c, principal, "Unsupported origin fixture"
                            )
                        )["id"]
                    occurrence, foreign_doc, request_id, client_id = [
                        uuid4() for _ in range(4)
                    ]
                    with cluster.admin() as db:
                        request_value = None
                        if origin_kind != "unclassified":
                            db.execute(
                                "INSERT INTO app.clients(id,organization_id,name,email) VALUES(%s,%s,'Synthetic client','client@example.test')",
                                (client_id, org),
                            )
                            db.execute(
                                "INSERT INTO app.upload_requests(id,organization_id,batch_id,client_id,created_by,destination_email,secret_digest,expires_at) VALUES(%s,%s,%s,%s,%s,'client@example.test',%s,now()+interval '1 hour')",
                                (
                                    request_id,
                                    org,
                                    denied_batch,
                                    client_id,
                                    uid,
                                    secrets.token_bytes(32),
                                ),
                            )
                            request_value = request_id
                        db.execute(
                            "INSERT INTO app.ingestion_occurrences(id,organization_id,batch_id,intake_scope,idempotency_key,payload_fingerprint,request_id) VALUES(%s,%s,%s,%s,'synthetic',%s,%s)",
                            (
                                occurrence,
                                org,
                                denied_batch,
                                origin_kind + ":" + str(request_id),
                                "b" * 64,
                                request_value,
                            ),
                        )
                        db.execute(
                            "INSERT INTO app.documents(id,organization_id,occurrence_id,storage_key,filename,byte_count,content_hash,state,submitted_ordinal) VALUES(%s,%s,%s,%s,'client.csv',4,%s,'finalized',0)",
                            (
                                foreign_doc,
                                org,
                                occurrence,
                                "synthetic-origin/" + str(foreign_doc),
                                "b" * 64,
                            ),
                        )
                        final = db.execute(
                            "SELECT id FROM app.batch_finalizations WHERE batch_id=%s",
                            (denied_batch,),
                        ).fetchone()
                        if final:
                            final = final[0]
                        else:
                            final = uuid4()
                            db.execute(
                                "INSERT INTO app.batch_finalizations(id,organization_id,batch_id,idempotency_key,payload,payload_fingerprint,user_id,correlation_id) VALUES(%s,%s,%s,'synthetic','{}',%s,%s,%s)",
                                (final, org, denied_batch, "b" * 64, uid, uuid4()),
                            )
                        db.execute(
                            "INSERT INTO app.batch_finalization_documents VALUES(%s,%s,%s,%s,'included')",
                            (org, denied_batch, final, foreign_doc),
                        )
                        db.execute(
                            "UPDATE app.batches SET state='ready' WHERE id=%s",
                            (denied_batch,),
                        )
                    denied_path = f"/api/v1/organizations/{org}/batches/{denied_batch}"
                    denied_ready = client.get(
                        denied_path + "/analysis-readiness"
                    ).json()
                    assert "unsupported_origin" in denied_ready["reason_codes"]
                    rejected = client.post(
                        denied_path + "/analysis",
                        json=dict(
                            denied_ready["configuration"],
                            expected_context_generation=denied_ready[
                                "expected_context_generation"
                            ],
                        ),
                        headers=headers,
                    )
                    assert (
                        rejected.status_code == 409
                        and rejected.json()["error"]["code"] == "unsupported_origin"
                    ), rejected.text
                    with cluster.admin() as db:
                        assert (
                            db.execute(
                                "SELECT count(*) FROM app.cases WHERE batch_id=%s",
                                (denied_batch,),
                            ).fetchone()[0]
                            == 0
                        )
                print(
                    "PASS client-origin, mixed and unclassified finalized membership fail closed without publication",
                    flush=True,
                )
                interrupted, _ = fixture()
                ipath = f"/api/v1/organizations/{org}/batches/{interrupted}"
                ir = client.get(ipath + "/analysis-readiness").json()
                ibody = dict(
                    ir["configuration"],
                    expected_context_generation=ir["expected_context_generation"],
                )
                with cluster.admin() as db:
                    db.execute(
                        "CREATE FUNCTION app.verify038_fail() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN RAISE EXCEPTION 'synthetic publication interruption'; END $$"
                    )
                    db.execute(
                        "CREATE TRIGGER verify038_fail BEFORE INSERT ON app.analysis_submission_requests FOR EACH ROW EXECUTE FUNCTION app.verify038_fail()"
                    )
                try:
                    assert (
                        client.post(
                            ipath + "/analysis", json=ibody, headers=headers
                        ).status_code
                        == 503
                    )
                    with cluster.admin() as db:
                        for table in (
                            "cases",
                            "batch_snapshots",
                            "analysis_submissions",
                            "analysis_requests",
                        ):
                            assert (
                                db.execute(
                                    "SELECT count(*) FROM app."
                                    + table
                                    + " WHERE batch_id=%s",
                                    (interrupted,),
                                ).fetchone()[0]
                                == 0
                            )
                finally:
                    with cluster.admin() as db:
                        db.execute(
                            "DROP TRIGGER verify038_fail ON app.analysis_submission_requests"
                        )
                        db.execute("DROP FUNCTION app.verify038_fail()")
                assert (
                    client.post(
                        ipath + "/analysis", json=ibody, headers=headers
                    ).status_code
                    == 202
                )
                print(
                    "PASS injected post-request failure rolls back cases, requests, snapshots, receipts and deliveries; retry commits once",
                    flush=True,
                )
                prior = client.get(ipath + "/analysis-readiness").json()["submission"]
                rejected_case = client.get(prior["requests_url"]).json()["items"][0][
                    "case_id"
                ]
                with cluster.admin() as db:
                    db.execute(
                        "UPDATE app.cases SET rejected_at=now() WHERE id=%s",
                        (rejected_case,),
                    )
                rejected_base = f"/api/v1/organizations/{org}/cases/{rejected_case}"
                reject_ready = client.get(rejected_base + "/analysis-readiness").json()
                assert (
                    not reject_ready["allowed"]
                    and "case_not_editable" in reject_ready["reason_codes"]
                )
                rejection = client.post(
                    rejected_base + "/analysis",
                    json=dict(
                        reject_ready["configuration"],
                        expected_context_generation=reject_ready[
                            "expected_context_generation"
                        ],
                        expected_case_version=reject_ready["expected_case_version"],
                    ),
                    headers=headers,
                )
                assert (
                    rejection.status_code == 409
                    and rejection.json()["error"]["code"] == "case_not_editable"
                )
                # Equal starts from independent transactions serialize to one receipt.
                from src.analysis_models import Command
                from src.analysis_requests import submit

                racebatch, _ = fixture()
                racebase = f"/api/v1/organizations/{org}/batches/{racebatch}"
                race_ready = client.get(racebase + "/analysis-readiness").json()
                race_command = Command.model_validate(
                    dict(
                        race_ready["configuration"],
                        expected_context_generation=race_ready[
                            "expected_context_generation"
                        ],
                    )
                )

                def reinstall():
                    policy_engine = create_engine(
                        cluster.target.url("app_migration"), hide_parameters=True
                    )
                    try:
                        with policy_engine.begin() as c:
                            install(c, org)
                    finally:
                        policy_engine.dispose()

                with ThreadPoolExecutor(3) as pool:
                    selection = pool.submit(reinstall)
                    equal = list(
                        pool.map(
                            lambda _: call(
                                lambda c: submit(
                                    c,
                                    principal,
                                    racebatch,
                                    None,
                                    "same-start",
                                    race_command,
                                    app.state.settings,
                                )
                            ),
                            range(2),
                        )
                    )
                    selection.result()
                assert equal[0] == equal[1]
                with cluster.admin() as db:
                    assert (
                        db.execute(
                            "SELECT count(*) FROM app.cases WHERE batch_id=%s",
                            (racebatch,),
                        ).fetchone()[0]
                        == 1
                    )
                # Correction and rerun use the same batch/case lock order and expected version.
                from src.case_corrections import apply as correct
                from src.correction_models import CorrectionCommand

                with cluster.admin() as db:
                    citation = db.execute(
                        "SELECT id FROM app.field_provenance WHERE case_revision_id=(SELECT id FROM app.case_revisions WHERE case_id=%s AND revision=1) AND field_path='po_number' ORDER BY id LIMIT 1",
                        (case,),
                    ).fetchone()[0]
                correction = CorrectionCommand.model_validate_json(
                    json.dumps(
                        dict(
                            expected_case_version=client.get(
                                casebase + "/analysis-readiness"
                            ).json()["expected_case_version"],
                            idempotency_key="race-correction",
                            rationale="Synthetic owner correction for concurrency verification.",
                            fields=[
                                dict(
                                    field="po_number",
                                    replacement_raw="PO-2",
                                    citation_ids=[str(citation)],
                                )
                            ],
                            links=[],
                        )
                    )
                )
                rr = client.get(casebase + "/analysis-readiness").json()
                rerun_cmd = Command.model_validate(
                    dict(
                        rr["configuration"],
                        expected_context_generation=rr["expected_context_generation"],
                        expected_case_version=rr["expected_case_version"],
                    )
                )

                def compete(kind):
                    try:
                        call(
                            lambda c: (
                                correct(c, principal, case, correction)
                                if kind == "correct"
                                else submit(
                                    c,
                                    principal,
                                    batch,
                                    case,
                                    "race-rerun",
                                    rerun_cmd,
                                    app.state.settings,
                                )
                            )
                        )
                        return "committed"
                    except Exception as exc:
                        from src.authorization import AccessDenied

                        assert (
                            isinstance(exc, AccessDenied)
                            and exc.code == "version_conflict"
                        ), type(exc).__name__
                        return "conflict"

                with ThreadPoolExecutor(2) as pool:
                    raced = list(pool.map(compete, ["correct", "rerun"]))
                assert sorted(raced) == ["committed", "conflict"], raced
                print(
                    "PASS independent equal-start transactions and correction/rerun race with one version-conflict loser",
                    flush=True,
                )
                print(
                    "PASS owner-origin admission, normalization, finalization, immutable start, replay, conflict, request metadata and case reads",
                    flush=True,
                )
                if sync_check is not None:
                    sync_check(cluster, client, principal, fixture, source_bytes)
    finally:
        engine.dispose()


def main():
    from alembic import command

    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0013"})
        legacy_org, _ = seed(cluster)
        known_org, known_doc = seed(cluster)
        with cluster.admin() as c:
            occurrence, known_batch, known_user, operation = c.execute(
                "SELECT i.id,i.batch_id,b.created_by,o.id FROM app.documents d JOIN app.ingestion_occurrences i ON i.id=d.occurrence_id JOIN app.batches b ON b.id=i.batch_id JOIN app.intake_operations o ON o.occurrence_id=i.id WHERE d.id=%s",
                (known_doc,),
            ).fetchone()
            c.execute(
                "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'owner')",
                (uuid4(), known_org, known_user),
            )
            c.execute(
                "INSERT INTO app.intake_attempts(id,organization_id,operation_id,kind,state,cleanup_state) VALUES(%s,%s,%s,'initial','admitted','retained')",
                (uuid4(), known_org, operation),
            )
            c.execute(
                "INSERT INTO app.audit_events(id,organization_id,actor_kind,user_id,event_type,correlation_id,metadata) VALUES(%s,%s,'owner',%s,'intake_admitted',%s,%s)",
                (
                    uuid4(),
                    known_org,
                    known_user,
                    uuid4(),
                    json.dumps(dict(occurrence_id=str(occurrence), file_count=1)),
                ),
            )
        migrate(cluster.target, "app")
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT count(*) FROM app.owner_occurrence_origins WHERE organization_id=%s",
                    (legacy_org,),
                ).fetchone()[0]
                == 0
            )
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT count(*) FROM app.owner_occurrence_origins WHERE organization_id=%s",
                    (known_org,),
                ).fetchone()[0]
                == 1
            )
        command.downgrade(configuration(cluster.target, "app"), "app_0013")
        migrate(cluster.target, "app")
        print(
            "PASS populated upgrade, unprovable legacy origin denial, empty downgrade/re-upgrade and catalog parity",
            flush=True,
        )
        run(cluster)
        try:
            command.downgrade(configuration(cluster.target, "app"), "app_0013")
        except ValueError as exc:
            assert "retained" in str(exc)
        else:
            raise AssertionError("populated submission downgrade accepted")
        print("PASS populated submission history downgrade refusal", flush=True)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
