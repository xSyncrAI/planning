"""037 acceptance on harness-owned disposable PostgreSQL; no ordinary targets."""

# Fixture SQL is kept intact for review.
# ruff: noqa: E501

import json
import secrets
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.verify_cases import accepted, fixtures
from database.verify_validation import seed


def run(cluster, discovery_probe=None):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
    from fastapi.testclient import TestClient
    from src.accounts import digest
    from src.apis import create_app
    from src.config import Settings

    org, doc = seed(cluster, document_state="finalized")
    fs, batch, user = fixtures(cluster, org, doc, 4)
    for item in fs:
        item["doc"] = doc
    result, _ = accepted(cluster, org, batch, fs[0])
    with cluster.admin() as c:
        analysis = c.execute(
            "SELECT snapshot_analysis_id FROM app.analysis_requests WHERE case_id=%s",
            (fs[0]["case"],),
        ).fetchone()[0]
        for peer in (fs[1], fs[3]):
            request, peer_result = uuid4(), uuid4()
            c.execute(
                "INSERT INTO app.analysis_requests(id,organization_id,case_id,batch_id,case_revision_id,snapshot_analysis_id,idempotency_key,input_payload,input_fingerprint,schema_version,business_pack_id,pack_version,expected_case_version) VALUES(%s,%s,%s,%s,%s,%s,'peer','{}',%s,'1','procure_to_pay','1',1)",
                (
                    request,
                    org,
                    peer["case"],
                    batch,
                    peer["revision"],
                    analysis,
                    "b" * 64,
                ),
            )
            c.execute(
                "INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition) VALUES(%s,%s,%s,%s,'{}',%s,'accepted')",
                (peer_result, org, peer["case"], request, "c" * 64),
            )
            c.execute(
                "UPDATE app.cases SET accepted_result_id=%s,last_accepted_outcome='auto_cleared',processing='completed' WHERE id=%s",
                (peer_result, peer["case"]),
            )

    f = fs[0]
    refs = {}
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
        c.execute(
            "UPDATE app.cases SET rejected_at=now() WHERE id=%s", (fs[3]["case"],)
        )
        c.execute(
            "INSERT INTO app.document_validations(document_id,organization_id,state,detected_profile,validated_hash) VALUES(%s,%s,'succeeded','txt',%s)",
            (doc, org, "b" * 64),
        )
        c.execute(
            "INSERT INTO app.document_normalizations(organization_id,document_id,state,validated_hash,policy_version,record_count,finding_count) VALUES(%s,%s,'succeeded',%s,'evidence-v1',1,0)",
            (org, doc, "b" * 64),
        )
        finalization = uuid4()
        c.execute(
            "INSERT INTO app.batch_finalizations(id,organization_id,batch_id,idempotency_key,payload,payload_fingerprint,user_id,correlation_id) VALUES(%s,%s,%s,'synthetic','{}',%s,%s,%s)",
            (finalization, org, batch, "a" * 64, user, uuid4()),
        )
        c.execute(
            "INSERT INTO app.batch_finalization_documents VALUES(%s,%s,%s,%s,'included')",
            (org, batch, finalization, doc),
        )
        c.execute("UPDATE app.batches SET state='ready' WHERE id=%s", (batch,))
        for x in fs:
            c.execute(
                "INSERT INTO app.case_revision_link_sets VALUES(%s,%s,%s,'current') ON CONFLICT DO NOTHING",
                (org, x["case"], x["revision"]),
            )
            c.execute(
                "INSERT INTO app.case_revision_evidence_links SELECT organization_id,case_id,%s,id FROM app.evidence_links WHERE organization_id=%s AND case_id=%s ON CONFLICT DO NOTHING",
                (x["revision"], org, x["case"]),
            )
        normalization, occurrence = c.execute(
            "SELECT n.id,d.occurrence_id FROM app.document_normalizations n JOIN app.documents d ON d.id=n.document_id WHERE d.id=%s",
            (doc,),
        ).fetchone()
        other_row = uuid4()
        c.execute(
            "INSERT INTO app.source_rows(id,organization_id,source_record_id,record_number,payload_raw,fields_raw) VALUES(%s,%s,%s,7,'synthetic','{}')",
            (other_row, org, f["source"]),
        )
        for fixture, field, raw, record in (
            (f, "po_number", "PO-1045", 2),
            (f, "quantity", "40.1250", 2),
            (f, "supplier_id", "SUP-1", 2),
            (f, "unit", "EA", 2),
            (f, "po_line_number", "1", 2),
            ({**f, "sourcerow": other_row}, "quantity", "28", 7),
            (fs[1], "po_number", "PO-OTHER", 2),
        ):
            ref = uuid4()
            c.execute(
                "INSERT INTO app.normalization_references(id,organization_id,normalization_id,occurrence_id,document_id,source_row_id,field_path,location,text_raw) VALUES(%s,%s,%s,%s,%s,%s,%s,%s::jsonb,%s)",
                (
                    ref,
                    org,
                    normalization,
                    occurrence,
                    doc,
                    fixture["sourcerow"],
                    field,
                    json.dumps(dict(kind="csv", record=record, column=field)),
                    raw,
                ),
            )
            key = (fixture["case"], field) if record == 2 else "wrong-row"
            refs[key] = c.execute(
                "SELECT id FROM app.field_provenance WHERE normalization_reference_id=%s",
                (ref,),
            ).fetchone()[0]
    citation = refs[f["case"], "po_number"]

    def states():
        with cluster.admin() as c:
            return c.execute(
                "SELECT id,input_revision,version,accepted_is_stale,rejected_at,accepted_result_id FROM app.cases WHERE organization_id=%s ORDER BY id",
                (org,),
            ).fetchall()

    immutable_tables = [
        "source_records",
        "source_rows",
        "supplier_versions",
        "purchase_order_versions",
        "receipt_line_versions",
        "analysis_requests",
        "analysis_results",
        "case_revisions",
        "case_line_revisions",
        "evidence_links",
        "field_provenance",
    ]
    with cluster.admin() as c:
        original_ids = {
            t: [r[0] for r in c.execute("SELECT id FROM app." + t).fetchall()]
            for t in immutable_tables
        }

    def fingerprint():
        with cluster.admin() as c:
            return [
                c.execute(
                    "SELECT md5(coalesce(string_agg(row_to_json(x)::text,'' ORDER BY id),'')) FROM app."
                    + t
                    + " x WHERE id=ANY(%s)",
                    (original_ids[t],),
                ).fetchone()[0]
                for t in immutable_tables
            ]

    def generation():
        with cluster.admin() as c:
            return c.execute(
                "SELECT context_generation FROM app.batches WHERE id=%s", (batch,)
            ).fetchone()[0]

    before = fingerprint()
    with tempfile.TemporaryDirectory(prefix="xs037-") as folder:
        profile = Path(folder) / "app.json"
        target = cluster.target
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
        base = f"/api/v1/organizations/{org}/cases/{f['case']}"
        headers = {
            "Origin": app.state.settings.account_trusted_origins[0],
            "X-CSRF-Token": secret,
        }
        with TestClient(app) as client:
            client.cookies.set("xs_owner_local", secret)

            def post(body, code=200, path=base):
                r = client.post(path + "/corrections", json=body, headers=headers)
                assert r.status_code == code, (r.status_code, r.text[:600])
                assert r.headers["cache-control"] == "no-store"
                return r.json()

            def command(key="first", version="1", raw="PO-1045"):
                return dict(
                    expected_case_version=version,
                    idempotency_key=key,
                    rationale="Verified synthetic invoice",
                    fields=[
                        dict(
                            field="po_number",
                            replacement_raw=raw,
                            citation_ids=[str(citation)],
                        )
                    ],
                )

            original = states()
            read = client.get(
                base + "/correction-sources", params={"field": "po_number"}
            )
            assert read.status_code == 200, read.text[:600]
            assert read.headers["cache-control"] == "no-store"
            assert read.json()["items"] == [
                dict(
                    id=str(citation),
                    document_id=str(doc),
                    record_number=2,
                    value="PO-1045",
                    truncated=False,
                )
            ]
            read = client.get(
                base + "/correction-sources",
                params={"field": "quantity", "line_id": str(f["line"])},
            )
            assert [item["id"] for item in read.json()["items"]] == [
                str(refs[f["case"], "quantity"])
            ]
            foreign_line = client.get(
                base + "/correction-sources",
                params={"field": "quantity", "line_id": str(fs[1]["line"])},
            )
            assert foreign_line.json()["items"] == []
            for wrong in (
                refs[fs[1]["case"], "po_number"],
                refs[f["case"], "supplier_id"],
            ):
                invalid_source = command(key="wrong-source")
                invalid_source["fields"][0]["citation_ids"] = [str(wrong)]
                post(invalid_source, 422)
            invalid_source = command(key="wrong-field")
            invalid_source["fields"][0].update(
                field="quantity", line_id=str(f["line"]), replacement_raw="28"
            )
            post(invalid_source, 422)
            invalid_source["fields"][0]["citation_ids"] = [str(refs["wrong-row"])]
            post(invalid_source, 422)
            assert states() == original

            receipt = post(command())
            assert (
                receipt["changed"]
                and receipt["input_revision"] == "2"
                and receipt["case_version"] == "2"
                and receipt["batch_context_generation"] == "2"
            )
            assert post(command()) == receipt and generation() == 2
            after = states()
            for old, new in zip(original, after, strict=True):
                if old[4] is not None:
                    assert old == new
                else:
                    assert new[2] == old[2] + 1
                    assert new[3] == (old[5] is not None)
                    assert new[1] == old[1] + (old[0] == f["case"])
            detail = client.get(base).json()
            assert (
                detail["po_number"] == "PO-1045"
                and detail["state"]["current_outcome"] is None
                and not detail["state"]["can_close"]
            )
            assert detail["accepted_analysis"]["id"] == str(result)
            assert (
                post(command(key="changed", version="1"), 409)["error"]["code"]
                == "version_conflict"
            )
            altered = command()
            altered["rationale"] = "Different command"
            assert post(altered, 409)["error"]["code"] == "idempotency_conflict"
            no_op = post(command(key="noop", version="2"))
            assert (
                not no_op["changed"]
                and no_op["case_version"] == "2"
                and generation() == 2
            )
            assert post(command(key="noop", version="2")) == no_op
            invalid = command(key="bad", version="2")
            invalid["fields"] = [
                dict(
                    line_id=str(f["line"]),
                    field="quantity",
                    replacement_raw="40.0001",
                    citation_ids=[str(refs[f["case"], "quantity"])],
                )
            ]
            post(invalid, 422)
            assert states() == after and generation() == 2
            # Exact numeric representations are compared without float conversion.
            numeric = command(key="numeric", version="2")
            numeric["fields"] = [
                dict(
                    line_id=str(f["line"]),
                    field="quantity",
                    replacement_raw="40.1250",
                    citation_ids=[str(refs[f["case"], "quantity"])],
                )
            ]
            assert not post(numeric)["changed"]
            numeric["idempotency_key"] = "quantity"
            numeric["fields"][0]["replacement_raw"] = "999999999999.999"
            changed = post(numeric)
            assert changed["case_version"] == "3" and generation() == 3
            assert (
                client.get(base).json()["lines"]["items"][0]["quantity"]
                == "999999999999.999"
            )
            # New-key rejected case edit never reopens it.
            post(
                command(key="rejected"),
                409,
                path=f"/api/v1/organizations/{org}/cases/{fs[3]['case']}",
            )
            # Inspect correction lineage and original revision independently.
            info = client.get(receipt["correction_url"])
            assert info.status_code == 200, info.text
            assert info.json()["actor_id"] == str(user)
            assert info.json()["authority_reference"] == "owner:" + str(user)
            operations = client.get(info.json()["operations"]["next_url"])
            assert operations.status_code == 200, operations.text
            assert operations.json()["items"][0]["before_value"] == "PO-1"
            assert operations.json()["items"][0]["after_value"] == "PO-1045"
            historical = client.get(base + f"/revisions/{f['revision']}")
            assert historical.status_code == 200, historical.text
            assert historical.json()["items"][0]["po_number"] == "PO-1"
            rationale = client.get(info.json()["rationale_url"])
            assert rationale.status_code == 200, rationale.text
            # Simultaneous equal requests serialize to one receipt.
            concurrent = command(key="concurrent", version="3", raw="PO-2000")
            with ThreadPoolExecutor(max_workers=2) as pool:
                outcomes = list(pool.map(lambda _: post(concurrent), range(2)))
            assert outcomes[0] == outcomes[1] and generation() == 4
            # Simultaneous different commands with one expected version conflict.
            bodies = [
                command(key="race" + str(i), version="4", raw="PO-" + str(3000 + i))
                for i in range(2)
            ]
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = list(
                    pool.map(
                        lambda body: client.post(
                            base + "/corrections", json=body, headers=headers
                        ),
                        bodies,
                    )
                )
            assert sorted(r.status_code for r in results) == [200, 409]
            assert generation() == 5
            # Failure after events began must undo correction AND peer invalidation.
            with cluster.admin() as c:
                c.execute(
                    "CREATE FUNCTION app.test037_abort() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.event_type='case_corrected' THEN RAISE EXCEPTION 'injected'; END IF; RETURN NEW; END $$"
                )
                c.execute(
                    "CREATE TRIGGER test037_abort BEFORE INSERT ON app.case_events FOR EACH ROW EXECUTE FUNCTION app.test037_abort()"
                )
            saved = states()
            post(command(key="rollback", version="5", raw="PO-9999"), 503)
            assert states() == saved and generation() == 5
            with cluster.admin() as c:
                c.execute("DROP TRIGGER test037_abort ON app.case_events")
                c.execute("DROP FUNCTION app.test037_abort()")
            assert (
                post(command(key="rollback", version="5", raw="PO-9999"))[
                    "case_version"
                ]
                == "6"
            )
            assert fingerprint() == before
            # Confirm an explicit supplier, preserve the old membership, and replay a link no-op.
            with cluster.admin() as c:
                supplier = c.execute(
                    "SELECT supplier_version_id FROM app.evidence_links WHERE id=%s",
                    (f["source"],),
                ).fetchone()[0]
            link_command = dict(
                expected_case_version="6",
                idempotency_key="confirm-supplier",
                rationale="Verified supplier evidence",
                fields=[],
                links=[
                    dict(
                        action="confirm",
                        relation="supplier",
                        target_id=str(supplier),
                        citation_ids=[str(citation)],
                    )
                ],
            )
            linked = post(link_command)
            assert linked["case_version"] == "7"
            current = client.get(base).json()
            assert any(e["state"] == "confirmed" for e in current["evidence"]["items"])
            link_command["idempotency_key"] = "link-noop"
            link_command["expected_case_version"] = "7"
            assert not post(link_command)["changed"]
            # A changed source identifier removes the authority of the prior confirmation.
            demote = command(key="demote", version="7")
            demote["fields"] = [
                dict(
                    field="supplier_id",
                    replacement_raw="SUP-2",
                    citation_ids=[str(refs[f["case"], "supplier_id"])],
                )
            ]
            assert post(demote)["case_version"] == "8"
            assert not any(
                e["state"] == "confirmed"
                for e in client.get(base).json()["evidence"]["items"]
            )
            # Conflicting logical interpretations cannot be selected by assertion.
            with cluster.admin() as c:
                record = uuid4()
                c.execute(
                    "INSERT INTO app.source_records(id,organization_id,document_id,record_kind,source_record_id,schema_version) VALUES(%s,%s,%s,'supplier','supplier-conflict','1')",
                    (record, org, doc),
                )
                c.execute(
                    "INSERT INTO app.supplier_versions(id,organization_id,source_record_id,schema_version,supplier_id) VALUES(%s,%s,%s,'1','SUP-1')",
                    (uuid4(), org, record),
                )
            link_command["idempotency_key"] = "ambiguous"
            link_command["expected_case_version"] = "8"
            post(link_command, 422)
            link_command["idempotency_key"] = "foreign"
            link_command["links"][0]["target_id"] = str(uuid4())
            post(link_command, 422)
            # PO, PO-line, receipt and email confirmations use typed source relationships.
            po, bad_line, good_line, receipt_target, email_target = [
                uuid4() for _ in range(5)
            ]
            with cluster.admin() as c:
                po_source, receipt_source, email_source = [uuid4() for _ in range(3)]
                for source, kind in [
                    (po_source, "po"),
                    (receipt_source, "receipt"),
                    (email_source, "email"),
                ]:
                    c.execute(
                        "INSERT INTO app.source_records(id,organization_id,document_id,record_kind,source_record_id,schema_version) VALUES(%s,%s,%s,%s,%s,'1')",
                        (source, org, doc, kind, str(source)),
                    )
                c.execute(
                    "INSERT INTO app.purchase_order_versions(id,organization_id,source_record_id,schema_version,supplier_id,po_number,currency) VALUES(%s,%s,%s,'1','SUP-2','PO-9999','USD')",
                    (po, org, po_source),
                )
                for number, identity, item in [
                    (1, bad_line, "ITEM-X"),
                    (2, good_line, "ITEM-1"),
                ]:
                    source_row = uuid4()
                    c.execute(
                        "INSERT INTO app.source_rows(id,organization_id,source_record_id,record_number,payload_raw,fields_raw) VALUES(%s,%s,%s,%s,'synthetic','{}')",
                        (source_row, org, po_source, number + 1),
                    )
                    c.execute(
                        "INSERT INTO app.purchase_order_line_versions(id,organization_id,po_version_id,source_row_id,po_line_number,item_code,unit,ordered_quantity,unit_price) VALUES(%s,%s,%s,%s,%s,%s,'EA',100,100)",
                        (identity, org, po, source_row, number, item),
                    )
                source_row = uuid4()
                c.execute(
                    "INSERT INTO app.source_rows(id,organization_id,source_record_id,record_number,payload_raw,fields_raw) VALUES(%s,%s,%s,2,'synthetic','{}')",
                    (source_row, org, receipt_source),
                )
                c.execute(
                    "INSERT INTO app.receipt_line_versions(id,organization_id,source_row_id,receipt_id,receipt_line_id,supplier_id,po_number,po_line_number,item_code,unit,received_quantity) VALUES(%s,%s,%s,'REC-1',1,'SUP-2','PO-9999',2,'ITEM-1','EA',100)",
                    (receipt_target, org, source_row),
                )
                c.execute(
                    "INSERT INTO app.email_versions(id,organization_id,source_record_id,schema_version,body_canonical,normalization_version) VALUES(%s,%s,%s,'1','Synthetic supporting email','1')",
                    (email_target, org, email_source),
                )

            discovery_finish = (
                discovery_probe(
                    cluster,
                    client,
                    base,
                    f,
                    dict(
                        supplier=supplier,
                        po=po,
                        po_line=good_line,
                        receipt=receipt_target,
                        email=email_target,
                    ),
                    states,
                    fingerprint,
                )
                if discovery_probe
                else None
            )

            def link(relation, target_id, line=False):
                value = dict(
                    action="confirm",
                    relation=relation,
                    target_id=str(target_id),
                    citation_ids=[str(citation)],
                )
                if line:
                    value["line_id"] = str(f["line"])
                return value

            joined = dict(
                expected_case_version="8",
                idempotency_key="contradictory-line",
                rationale="Verify related synthetic order",
                fields=[
                    dict(
                        line_id=str(f["line"]),
                        field="unit",
                        replacement_raw="EA",
                        citation_ids=[str(refs[f["case"], "unit"])],
                    ),
                    dict(
                        line_id=str(f["line"]),
                        field="po_line_number",
                        replacement_raw="1",
                        citation_ids=[str(refs[f["case"], "po_line_number"])],
                    ),
                ],
                links=[link("po", po), link("po_line", bad_line, True)],
            )
            saved = states()
            post(joined, 422)
            assert states() == saved
            joined["idempotency_key"] = "related-evidence"
            joined["fields"][1]["replacement_raw"] = "2"
            joined["links"] = [
                link("po", po),
                link("po_line", good_line, True),
                link("receipt", receipt_target, True),
                link("email", email_target),
            ]
            related = post(joined)
            assert related["case_version"] == "9"
            if discovery_finish:
                discovery_finish()
            current = client.get(base).json()
            assert (
                len(
                    [
                        e
                        for e in current["evidence"]["items"]
                        if e["state"] == "confirmed"
                    ]
                )
                == 4
            )
            meta = client.get(related["correction_url"]).json()
            assert client.get(meta["operations"]["next_url"]).status_code == 200
            # Missing and foreign case identities disclose the same generic not-found.
            post(command(), 404, path=f"/api/v1/organizations/{org}/cases/{uuid4()}")
            current_revision = client.get(base).json()["revision_id"]
            typed_links = client.get(
                base + "/revisions/" + current_revision + "/evidence"
            ).json()["items"]
            po_link = next(
                x
                for x in typed_links
                if x["po_version_id"] == str(po) and x["state"] == "confirmed"
            )
            cannot_reject = dict(
                expected_case_version="9",
                idempotency_key="reject-confirmed",
                rationale="Invalid candidate action",
                fields=[],
                links=[
                    dict(
                        action="reject",
                        relation="po",
                        target_id=str(po),
                        link_id=po_link["id"],
                        citation_ids=[str(citation)],
                    )
                ],
            )
            post(cannot_reject, 422)
            candidate = next(
                x
                for x in typed_links
                if x["supplier_version_id"] == str(supplier)
                and x["state"] == "candidate"
            )
            rejection = dict(
                expected_case_version="9",
                idempotency_key="reject-candidate",
                rationale="Preserve conflicting candidate as rejected",
                fields=[],
                links=[
                    dict(
                        action="reject",
                        relation="supplier",
                        target_id=str(supplier),
                        link_id=candidate["id"],
                        citation_ids=[str(citation)],
                    )
                ],
            )
            rejected = post(rejection)
            assert rejected["case_version"] == "10"
            current_revision = client.get(base).json()["revision_id"]
            rejected_link = next(
                x
                for x in client.get(
                    base + "/revisions/" + current_revision + "/evidence"
                ).json()["items"]
                if x["state"] == "rejected"
            )
            rejection["expected_case_version"] = "10"
            rejection["idempotency_key"] = "remove-link"
            rejection["links"][0].update(action="remove", link_id=rejected_link["id"])
            assert post(rejection)["case_version"] == "11"
            # Finalized membership never makes excluded or security-failed evidence usable.
            for ordinal, disposition, validation_state in [
                (1, "excluded", "succeeded"),
                (2, "included", "failed"),
            ]:
                blocked_doc, blocked_source, blocked_target, blocked_citation = [
                    uuid4() for _ in range(4)
                ]
                with cluster.admin() as conn:
                    conn.execute(
                        "INSERT INTO app.documents(id,organization_id,occurrence_id,storage_key,filename,byte_count,content_hash,state,submitted_ordinal) SELECT %s,organization_id,occurrence_id,%s,'synthetic.txt',4,content_hash,%s,%s FROM app.documents WHERE id=%s",
                        (
                            blocked_doc,
                            str(blocked_doc),
                            "finalized"
                            if validation_state == "succeeded"
                            else "failed",
                            ordinal,
                            doc,
                        ),
                    )
                    conn.execute(
                        "INSERT INTO app.document_validations(document_id,organization_id,state,detected_profile,validated_hash,reason) VALUES(%s,%s,%s,'txt',%s,%s)",
                        (
                            blocked_doc,
                            org,
                            validation_state,
                            "b" * 64,
                            None
                            if validation_state == "succeeded"
                            else "malware_detected",
                        ),
                    )
                    conn.execute(
                        "INSERT INTO app.document_normalizations(organization_id,document_id,state,validated_hash,policy_version,record_count,finding_count) VALUES(%s,%s,'succeeded',%s,'evidence-v1',1,0)",
                        (org, blocked_doc, "b" * 64),
                    )
                    conn.execute(
                        "INSERT INTO app.batch_finalization_documents VALUES(%s,%s,%s,%s,%s)",
                        (org, batch, finalization, blocked_doc, disposition),
                    )
                    conn.execute(
                        "INSERT INTO app.source_records(id,organization_id,document_id,record_kind,source_record_id,schema_version) VALUES(%s,%s,%s,'supplier',%s,'1')",
                        (blocked_source, org, blocked_doc, str(blocked_source)),
                    )
                    conn.execute(
                        "INSERT INTO app.supplier_versions(id,organization_id,source_record_id,schema_version,supplier_id) VALUES(%s,%s,%s,'1','SUP-BLOCKED')",
                        (blocked_target, org, blocked_source),
                    )
                    conn.execute(
                        "INSERT INTO app.field_provenance(id,organization_id,document_id,case_revision_id,field_path,location_kind,record_number,column_name,text_raw,method) VALUES(%s,%s,%s,%s,'supplier_id','csv',2,'supplier_id','SUP-BLOCKED','synthetic')",
                        (blocked_citation, org, blocked_doc, f["revision"]),
                    )
                prohibited = dict(
                    expected_case_version="11",
                    idempotency_key="blocked-" + str(ordinal),
                    rationale="Must remain unusable",
                    fields=[],
                    links=[
                        dict(
                            action="candidate",
                            relation="supplier",
                            target_id=str(blocked_target),
                            citation_ids=[str(blocked_citation)],
                        )
                    ],
                )
                saved = states()
                post(prohibited, 422)
                assert states() == saved
                if discovery_probe:
                    hidden = client.get(
                        base + "/link-targets?relation=supplier&q=SUP-BLOCKED"
                    )
                    assert hidden.status_code == 200 and hidden.json()["items"] == []
                    assert (
                        client.get(
                            base
                            + "/link-targets/supplier/"
                            + str(blocked_target)
                            + "/citations"
                        ).status_code
                        == 404
                    )
            # Traverse bounded correction history and reject a stale continuation after an edit.
            first_page = client.get(base + "/corrections?limit=1")
            assert first_page.status_code == 200, first_page.text
            next_url = first_page.json()["next_url"]
            assert next_url
            assert client.get(next_url).status_code == 200
            # A security fence must wait until the authorized correction transaction commits.
            from src import case_corrections as correction_service

            original_scalar = correction_service.scalar
            with ThreadPoolExecutor(max_workers=1) as pool:
                pending = []

                def fence():
                    with cluster.admin() as conn:
                        conn.execute("SET application_name='xs037-fence'")
                        conn.execute(
                            "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                            (org,),
                        )

                def observe_publish(conn, sql, **params):
                    if "app.publish_case_correction" in sql and not pending:
                        pending.append(pool.submit(fence))
                        deadline = time.monotonic() + 5
                        while time.monotonic() < deadline:
                            with cluster.admin() as observer:
                                blocked = observer.execute(
                                    "SELECT EXISTS(SELECT 1 FROM pg_stat_activity WHERE application_name='xs037-fence' AND wait_event_type='Lock')"
                                ).fetchone()[0]
                            if blocked:
                                break
                            time.sleep(0.01)
                        assert blocked, "validation fence was not serialized"
                    return original_scalar(conn, sql, **params)

                with patch.object(
                    correction_service, "scalar", side_effect=observe_publish
                ):
                    race = post(
                        command(key="security-race", version="11", raw="PO-7777")
                    )
                pending[0].result(timeout=5)
                assert race["case_version"] == "12"
            assert client.get(next_url).status_code == 409
            post(command(key="after-fence", version="12", raw="PO-6666"), 422)
            with cluster.admin() as conn:
                conn.execute(
                    "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                    (org,),
                )
            # Publish no client-supplied actor even through the direct narrow capability.
            from sqlalchemy import create_engine, text
            from sqlalchemy.exc import DBAPIError

            engine = create_engine(cluster.target.url("app"), hide_parameters=True)
            try:
                with engine.begin() as conn:
                    conn.exec_driver_sql("SET LOCAL ROLE xs_app")
                    try:
                        with conn.begin_nested():
                            conn.execute(
                                text(
                                    "UPDATE app.case_revisions SET invoice_number=invoice_number"
                                )
                            )
                    except DBAPIError as error:
                        assert error.orig.sqlstate == "42501"
                    else:
                        raise AssertionError("direct revision update was allowed")
            finally:
                engine.dispose()
            client_engine = create_engine(
                cluster.target.url("client"), hide_parameters=True
            )
            try:
                with client_engine.begin() as conn:
                    conn.exec_driver_sql("SET LOCAL ROLE xs_client")
                    try:
                        with conn.begin_nested():
                            conn.execute(
                                text("SELECT app.lock_case_correction(:org,:case)"),
                                dict(org=org, case=f["case"]),
                            )
                    except DBAPIError as error:
                        assert error.orig.sqlstate == "42501"
                    else:
                        raise AssertionError("client capability could correct a case")
            finally:
                client_engine.dispose()
            with cluster.admin() as conn:
                foreign_case, foreign_org, foreign_revision, foreign_actor = (
                    conn.execute(
                        "SELECT c.id,c.organization_id,r.id,b.created_by FROM app.cases c JOIN app.case_revisions r ON r.organization_id=c.organization_id AND r.case_id=c.id JOIN app.batches b ON b.organization_id=c.organization_id AND b.id=c.batch_id WHERE c.organization_id<>%s LIMIT 1",
                        (org,),
                    ).fetchone()
                )
                foreign_command = uuid4()
                conn.execute(
                    "INSERT INTO app.case_correction_commands(id,organization_id,case_id,idempotency_key,payload_fingerprint,actor_id,authority_reference,rationale,base_revision_id,revision_id,changed,receipt) VALUES(%s,%s,%s,'foreign-fixture',%s,%s,'synthetic','Foreign synthetic receipt',%s,%s,false,'{}')",
                    (
                        foreign_command,
                        foreign_org,
                        foreign_case,
                        "a" * 64,
                        foreign_actor,
                        foreign_revision,
                        foreign_revision,
                    ),
                )
            post(
                command(), 404, path=f"/api/v1/organizations/{org}/cases/{foreign_case}"
            )
            engine = create_engine(cluster.target.url("app"), hide_parameters=True)
            try:
                with engine.begin() as conn:
                    conn.exec_driver_sql("SET LOCAL ROLE xs_app")
                    conn.execute(
                        text(
                            "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                        ),
                        dict(org=str(org), uid=str(user)),
                    )
                    assert (
                        conn.scalar(
                            text(
                                "SELECT count(*) FROM app.case_correction_commands WHERE id=:id"
                            ),
                            dict(id=foreign_command),
                        )
                        == 0
                    )
                    assert (
                        conn.scalar(
                            text("SELECT app.lock_case_correction(:org,:case)"),
                            dict(org=org, case=foreign_case),
                        )["error"]
                        == "not_found"
                    )
                    try:
                        with conn.begin_nested():
                            conn.execute(
                                text("SELECT app.lock_case_correction(:org,:case)"),
                                dict(org=foreign_org, case=foreign_case),
                            )
                    except DBAPIError as error:
                        assert error.orig.sqlstate == "42501"
                    else:
                        raise AssertionError("foreign correction helper was allowed")
            finally:
                engine.dispose()
            forged = command(key="forged-actor")
            forged["actor_id"] = str(foreign_actor)
            post(forged, 422)
            # Failed authority and unsafe evidence cannot mutate state.
            for role in ["reviewer", "viewer"]:
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.memberships SET role=%s WHERE organization_id=%s AND user_id=%s",
                        (role, org, user),
                    )
                post(command(), 403)
                assert (
                    client.get(base + "/correction-sources?field=po_number").status_code
                    == 403
                )
                assert client.get(receipt["correction_url"]).status_code == 200
                engine = create_engine(cluster.target.url("app"), hide_parameters=True)
                try:
                    with engine.begin() as conn:
                        conn.exec_driver_sql("SET LOCAL ROLE xs_app")
                        conn.execute(
                            text(
                                "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                            ),
                            dict(org=str(org), uid=str(user)),
                        )
                        try:
                            with conn.begin_nested():
                                conn.execute(
                                    text("SELECT app.lock_case_correction(:org,:case)"),
                                    dict(org=org, case=f["case"]),
                                )
                        except DBAPIError as error:
                            assert error.orig.sqlstate == "42501"
                        else:
                            raise AssertionError(
                                "direct non-owner correction was allowed"
                            )
                finally:
                    engine.dispose()
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.memberships SET role='owner' WHERE organization_id=%s AND user_id=%s",
                    (org, user),
                )
            r = client.post(
                base + "/corrections",
                json=command(),
                headers={"Origin": headers["Origin"]},
            )
            assert r.status_code == 403
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                    (org,),
                )
            post(command(key="fenced", version="12", raw="PO-8888"), 422)
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.memberships SET revoked_at=now() WHERE organization_id=%s AND user_id=%s",
                    (org, user),
                )
            post(command(), 403)
    with cluster.admin() as c:
        assert (
            c.execute(
                "SELECT count(*) FROM app.analysis_results WHERE organization_id=%s",
                (org,),
            ).fetchone()[0]
            == 3
        )
    assert fingerprint() == before
    print(
        "PASS 037: correction source field and invoice/line binding, atomic corrections, exact values, no-op/replay, batch peer invalidation, rejected/pending peers, history, version conflicts, concurrent writers, rollback, CSRF, roles, validation fences and immutable source/results",
        flush=True,
    )


def main():
    cluster = DisposableCluster().start()
    try:
        from alembic import command

        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0012"})
        org, doc = seed(cluster)
        fs, legacy_batch, _ = fixtures(cluster, org, doc, 1)
        f = fs[0]
        f["doc"] = doc
        accepted(cluster, org, legacy_batch, f)
        historical = uuid4()
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO app.case_revisions(id,organization_id,case_id,revision) VALUES(%s,%s,%s,2)",
                (historical, org, f["case"]),
            )
            c.execute("UPDATE app.cases SET input_revision=2 WHERE id=%s", (f["case"],))
        # Exercise 037's own reversible adoption before later revisions
        # deliberately retain immutable snapshot history. Run the service
        # regression suite against the full current head after re-upgrade.
        migrate(cluster.target, "app", "app_0013")
        with cluster.admin() as c:
            qualities = dict(
                c.execute(
                    "SELECT revision_id,quality FROM app.case_revision_link_sets WHERE case_id=%s",
                    (f["case"],),
                ).fetchall()
            )
            assert (
                qualities[f["revision"]] == "unknown"
                and qualities[historical] == "legacy_current"
            )
            assert (
                c.execute(
                    "SELECT count(*) FROM app.case_revision_evidence_links WHERE case_id=%s AND revision_id=%s",
                    (f["case"], historical),
                ).fetchone()[0]
                == 1
            )
            assert (
                c.execute(
                    "SELECT count(*) FROM app.case_revision_evidence_links WHERE case_id=%s AND revision_id=%s",
                    (f["case"], f["revision"]),
                ).fetchone()[0]
                == 0
            )
        # Harness-only rollback removes new empty correction storage, preserving old data.
        command.downgrade(configuration(cluster.target, "app"), "app_0012")
        migrate(cluster.target, "app")
        print(
            "PASS 037: populated legacy adoption, unknown historical membership, harness downgrade/re-upgrade and catalog parity",
            flush=True,
        )
        run(cluster)
        try:
            command.downgrade(configuration(cluster.target, "app"), "app_0012")
        except ValueError as error:
            assert "history must be retained" in str(error)
        else:
            raise AssertionError("populated correction history downgrade was allowed")
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
