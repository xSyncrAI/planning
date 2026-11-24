"""PDF pending publication through real owner HTTP APIs; zero provider calls."""

# Keep SQL statements intact for review.
# ruff: noqa: E501

import base64
import hashlib
import json
import secrets
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_validation import seed

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from src.contracts.business_transport import fingerprint  # noqa: E402


def run(cluster):
    from fastapi.testclient import TestClient
    from src import intake
    from src.accounts import digest
    from src.analysis_models import Command
    from src.analysis_policy import install
    from src.analysis_requests import submit
    from src.apis import create_app
    from src.authorization import AccessDenied, Principal

    # Independent SQL outcome guard includes positive clean acceptance; it must
    # not achieve safety merely by returning review for every PDF.
    from src.business_policy import validate
    from src.config import Settings
    from src.contracts.business_v4 import BusinessSubmissionV4

    clean_env = json.loads(
        (ROOT / "backend/tests/integration/pdf-clean-envelope.json").read_text()
    )
    clean_result = json.loads(
        (ROOT / "backend/tests/integration/pdf-clean-result.json").read_text()
    )
    validate(
        clean_result, BusinessSubmissionV4.model_validate_json(json.dumps(clean_env))
    )
    with cluster.admin() as c:
        c.execute("SET ROLE xs_gate")
        for member in clean_env["context"]["registry"]:
            assert c.execute(
                "SELECT app.pdf_clearance_guard(%s,%s,%s)",
                (json.dumps(clean_result), json.dumps(clean_env), member["case_id"]),
            ).fetchone()[0]
        persisted_env = json.loads(
            (ROOT / "backend/tests/integration/pdf-persisted-envelope.json").read_text()
        )
        persisted_result = json.loads(
            (ROOT / "backend/tests/integration/pdf-persisted-result.json").read_text()
        )
        for member in persisted_env["context"]["registry"]:
            assert c.execute(
                "SELECT app.pdf_clearance_guard(%s,%s,%s)",
                (
                    json.dumps(persisted_result),
                    json.dumps(persisted_env),
                    member["case_id"],
                ),
            ).fetchone()[0]
        for change in ("uncertain", "amount", "quantity", "duplicate"):
            import copy

            bad = copy.deepcopy(clean_result)
            if change == "uncertain":
                next(
                    f
                    for f in bad["extractions"][0]["fields"]
                    if f["field_path"] == "header.tax"
                )["uncertain"] = True
            elif change in {"amount", "quantity"}:
                path = (
                    "header.invoice_total" if change == "amount" else "lines.1.quantity"
                )
                next(
                    f
                    for f in bad["extractions"][0]["fields"]
                    if f["field_path"] == path
                )["raw"] = "999"
            else:
                next(
                    f
                    for f in bad["extractions"][0]["fields"]
                    if f["field_path"] == "header.invoice_number"
                )["raw"] = "INV-CSV"
            target = next(
                m
                for m in clean_env["context"]["registry"]
                if m["source_record_id"]
                == clean_env["documents"][-1]["source_records"][0]["id"]
            )
            assert not c.execute(
                "SELECT app.pdf_clearance_guard(%s,%s,%s)",
                (json.dumps(bad), json.dumps(clean_env), target["case_id"]),
            ).fetchone()[0]
        c.execute("RESET ROLE")
    print(
        "PASS independent SQL clean PDF clearance and unknown/arithmetic/shared-demand/duplicate denial",
        flush=True,
    )
    org, _ = seed(cluster)
    secret = secrets.token_urlsafe(32)
    with cluster.admin() as c:
        user = c.execute(
            "SELECT created_by FROM app.batches WHERE organization_id=%s", (org,)
        ).fetchone()[0]
        c.execute("UPDATE app.users SET verified_at=now() WHERE id=%s", (user,))
        c.execute(
            "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'owner')",
            (uuid4(), org, user),
        )
        c.execute(
            "INSERT INTO app.user_credentials(id,user_id,kind,password_hash,version) VALUES(%s,%s,'password','synthetic',1)",
            (uuid4(), user),
        )
        c.execute(
            "INSERT INTO app.owner_sessions(id,user_id,secret_digest,proof_digest,credential_version,expires_at) VALUES(%s,%s,%s,%s,1,now()+interval '1 hour')",
            (uuid4(), user, digest(secret), digest(secret)),
        )
    principal = Principal(user, org, "owner")
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)
    operator = create_engine(cluster.target.url("app_migration"), hide_parameters=True)
    with operator.begin() as c:
        install(c, org)
    operator.dispose()
    candidate = json.loads(
        (ROOT / "backend/contracts/candidates/pdf-v4-1/submission.json").read_text()
    )
    pdf = candidate["documents"][-1]
    config = candidate["request"]["configuration"]["extraction"]

    def replay_pdf(envelope):
        import subprocess

        process = subprocess.run(
            [
                str(ROOT / "agentic-workflow/.venv/bin/python"),
                "-I",
                "-c",
                "import sys;sys.path.insert(0,"
                + repr(str(ROOT / "agentic-workflow"))
                + ");from tests.integration.pdf_replay_peer import main;import asyncio;asyncio.run(main())",
            ],
            input=envelope.model_dump_json(),
            text=True,
            capture_output=True,
            timeout=60,
            env={"LANG": "C.UTF-8", "PYTHONDONTWRITEBYTECODE": "1"},
        )
        assert process.returncode == 0, process.stderr
        return json.loads(process.stdout)

    def call(callback):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:user,true)"
                ),
                dict(org=str(org), user=str(user)),
            )
            return callback(c)

    prepared_documents = {}

    def fixture(count=2, document=pdf):
        raw = base64.b64decode(document["content"])
        batch = call(
            lambda c: intake.create(c, principal, "Synthetic PDF publication")
        )["id"]
        attempt = call(lambda c: intake.reserve(c, principal, batch, "upload"))
        docs = [uuid4() for _ in range(count)]
        call(
            lambda c: intake.admit(
                c,
                principal,
                attempt,
                [
                    dict(
                        id=str(doc),
                        filename="invoice.pdf",
                        media_type="application/pdf",
                        byte_count=len(raw),
                        content_hash=hashlib.sha256(raw).hexdigest(),
                    )
                    for doc in docs
                ],
                uuid4(),
            )
        )
        with cluster.admin() as c:
            for doc in docs:
                c.execute(
                    "UPDATE app.documents SET state='validated' WHERE id=%s", (doc,)
                )
                c.execute(
                    "INSERT INTO app.document_validations(document_id,organization_id,state,detected_profile,validated_hash) VALUES(%s,%s,'succeeded','pdf',%s)",
                    (doc, org, document["content_hash"]),
                )
        result = call(
            lambda c: intake.finalize(c, principal, batch, "final", docs, [], uuid4())
        )
        assert "receipt" in result
        prepared_documents.update({str(doc): document for doc in docs})
        return batch, docs

    def prepare(docs):
        for _ in docs:
            claim = call(lambda c: c.scalar(text("SELECT app.claim_pdf_preparation()")))
            assert claim and claim["document_id"] in {str(d) for d in docs}
            assert call(
                lambda c, claim=claim: c.scalar(
                    text(
                        "SELECT app.publish_pdf_preparation(:org,:doc,:token,CAST(:payload AS jsonb),:digest)"
                    ),
                    dict(
                        org=org,
                        doc=claim["document_id"],
                        token=claim["claim_token"],
                        payload=json.dumps(
                            prepared_documents[claim["document_id"]]["preparation"]
                        ),
                        digest=prepared_documents[claim["document_id"]][
                            "preparation_fingerprint"
                        ],
                    ),
                )
            )

    def capability(available):
        e = create_engine(cluster.target.url("sync"), hide_parameters=True)
        try:
            with e.begin() as c:
                c.exec_driver_sql("SET LOCAL ROLE xs_sync")
                assert c.scalar(
                    text("SELECT app.pdf_capability_heartbeat(:worker,:available)"),
                    dict(
                        worker="00000000-0000-0000-0000-000000000072",
                        available=available,
                    ),
                )
        finally:
            e.dispose()

    try:
        with tempfile.TemporaryDirectory(prefix="xs072-publication-") as folder:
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
            settings = Settings(
                _env_file=None,
                account_local_http=True,
                business_database_file=str(profile),
                extraction_configuration=config,
                intake_quarantine_root=str(Path(folder).resolve() / "quarantine"),
            )
            app = create_app(settings)
            batch, docs = fixture()
            base = f"/api/v1/organizations/{org}/batches/{batch}"
            headers = {
                "Origin": settings.account_trusted_origins[0],
                "X-CSRF-Token": secret,
                "Idempotency-Key": "pdf-start",
            }
            with TestClient(app) as client:
                client.cookies.set("xs_owner_local", secret)
                first = client.get(base + "/analysis-readiness")
                assert first.status_code == 200, first.text
                assert not first.json()["allowed"]
                prepare(docs)
                pending = client.get(base + "/analysis-readiness")
                assert pending.status_code == 200, pending.text
                assert "pdf_extraction_unavailable" in pending.json()["reason_codes"]
                capability(True)  # Controlled capability peer; not execution evidence.
                ready = client.get(base + "/analysis-readiness")
                assert ready.status_code == 200, ready.text
                ready = ready.json()
                assert ready["allowed"] and ready["invoice_count"] == 2, ready
                body = dict(
                    ready["configuration"],
                    expected_context_generation=ready["expected_context_generation"],
                )
                try:
                    call(
                        lambda c: submit(
                            c,
                            principal,
                            batch,
                            None,
                            "capacity-check",
                            Command.model_validate(body),
                            settings.model_copy(update={"analysis_max_cases": 1}),
                        )
                    )
                except AccessDenied as exc:
                    assert exc.code == "analysis_capacity_exceeded"
                else:
                    raise AssertionError("reduced publication capacity was ignored")
                with cluster.admin() as c:
                    assert (
                        c.execute(
                            "SELECT count(*) FROM app.cases WHERE batch_id=%s", (batch,)
                        ).fetchone()[0]
                        == 0
                    )
                stale = client.post(
                    base + "/analysis",
                    json=dict(body, expected_context_generation="999"),
                    headers=dict(headers, **{"Idempotency-Key": "stale-context"}),
                )
                assert (
                    stale.status_code == 409
                    and stale.json()["error"]["code"] == "version_conflict"
                ), stale.text
                injected = client.post(
                    base + "/analysis",
                    json=dict(body, extraction=config),
                    headers=headers,
                )
                assert injected.status_code == 422, injected.text
                started = client.post(base + "/analysis", json=body, headers=headers)
                assert started.status_code == 202, started.text
                receipt = started.json()
                replay = client.post(base + "/analysis", json=body, headers=headers)
                assert replay.status_code == 202 and replay.json() == receipt, (
                    replay.text
                )
                conflict = client.post(
                    base + "/analysis",
                    json=body,
                    headers=dict(headers, **{"Idempotency-Key": "another-start"}),
                )
                assert conflict.status_code == 409, conflict.text
                page = client.get(receipt["requests_url"])
                assert page.status_code == 200, page.text
                requests = page.json()["items"]
                assert len(requests) == 2 and len({r["case_id"] for r in requests}) == 2
                for request in requests:
                    detail = client.get(
                        f"/api/v1/organizations/{org}/cases/{request['case_id']}"
                    )
                    assert detail.status_code == 200, detail.text
                    assert "OPENAI_API_KEY" not in detail.text
                    pending_extraction = client.get(
                        detail.json()["extraction_url"] + "?limit=2"
                    )
                    assert pending_extraction.status_code == 200, (
                        pending_extraction.text
                    )
                    assert pending_extraction.json()["metadata"]["state"] == "pending"
                    assert all(
                        f["original_value"] is None and f["classification"] == "unknown"
                        for f in pending_extraction.json()["items"]
                    )
                    assert pending_extraction.json()["next_url"]
                with cluster.admin() as c:
                    frozen = [
                        r[0]
                        for r in c.execute(
                            "SELECT input_payload FROM app.analysis_requests WHERE batch_id=%s",
                            (batch,),
                        )
                    ]
                    assert all(
                        r["configuration"]["extraction"] == config
                        and r["extraction_generation"] == receipt["id"]
                        for r in frozen
                    )
                    revisions = c.execute(
                        "SELECT r.invoice_number,r.invoice_total,l.line_number,l.quantity FROM app.cases c JOIN app.case_revisions r ON r.organization_id=c.organization_id AND r.case_id=c.id JOIN app.case_line_revisions l ON l.organization_id=r.organization_id AND l.case_revision_id=r.id WHERE c.batch_id=%s",
                        (batch,),
                    ).fetchall()
                    assert len(revisions) == 2 and all(
                        tuple(r) == (None, None, None, None) for r in revisions
                    )
                    assert (
                        c.execute(
                            "SELECT count(*) FROM app.analysis_results"
                        ).fetchone()[0]
                        == 0
                    )
                # Real restricted sync hydration freezes admitted bytes, never a
                # current-context or model lookup. Historical retry uses that envelope.
                import copy

                from src.sync_mapping import MappingFailure, hydrate
                from src.sync_store import SyncStore

                sync_profile = Path(folder) / "sync.json"
                sync_profile.write_text(
                    json.dumps(
                        dict(
                            host=target.host,
                            port=target.port,
                            database=target.database,
                            capability="sync",
                            **target.credentials["sync"],
                        )
                    )
                )
                sync_profile.chmod(0o600)
                root = Path(folder).resolve() / "quarantine"
                root.mkdir(mode=0o700)
                with cluster.admin() as c:
                    keys = c.execute(
                        "SELECT id,storage_key FROM app.documents WHERE id=ANY(%s)",
                        (docs,),
                    ).fetchall()
                for did, key in keys:
                    path = root / key
                    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                    path.write_bytes(
                        base64.b64decode(prepared_documents[str(did)]["content"])
                    )
                    path.chmod(0o600)
                sync = SyncStore(str(sync_profile))
                try:
                    job = sync.claim()
                    assert job and job["request_id"] in {r["id"] for r in requests}
                    source = sync.owned("sync_sources", job)
                    envelope = hydrate(copy.deepcopy(source), root, integrated=True)
                    assert envelope.transport_version == "durable-business-v4"
                    assert (
                        len(envelope.documents) == 2
                        and len(envelope.context.registry) == 2
                    )
                    assert all(
                        d.profile == "pdf"
                        and d.content
                        == prepared_documents[str(d.document_id)]["content"]
                        for d in envelope.documents
                    )
                    bad = copy.deepcopy(source)
                    bad["documents"][0]["preparation_fingerprint"] = "0" * 64
                    try:
                        hydrate(bad, root, integrated=True)
                        raise AssertionError("tampered preparation admitted")
                    except ValueError:
                        pass
                    assert sync.owned(
                        "sync_freeze", job, payload=envelope.model_dump(mode="json")
                    )
                    pending_page = client.get(
                        f"/api/v1/organizations/{org}/cases/{envelope.request.case_id}/extraction?limit=2"
                    ).json()
                    pending_cursor_url = pending_page["next_url"]
                    replay_source = sync.owned("sync_sources", job)
                    assert hydrate(replay_source, root, integrated=True) == envelope
                    with cluster.admin() as c:
                        c.execute(
                            "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                            (org,),
                        )
                    try:
                        sync.owned("sync_sources", job)
                        raise AssertionError(
                            "revoked evidence authority bypassed frozen replay"
                        )
                    except MappingFailure as exc:
                        assert exc.code == "evidence_unavailable"
                    finally:
                        with cluster.admin() as c:
                            c.execute(
                                "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                                (org,),
                            )
                    assert (
                        hydrate(sync.owned("sync_sources", job), root, integrated=True)
                        == envelope
                    )
                    # A provider-free, synthetic retained-record peer runs the real
                    # workflow graph; application acceptance is independent.
                    from src.sync_mapping import validate_result

                    output = replay_pdf(envelope)
                    validate_result(output, envelope)
                    forged = copy.deepcopy(output)
                    next(f for f in forged["extractions"][0]["fields"] if f["raw"])[
                        "raw"
                    ] = "forged with genuine citation"
                    try:
                        sync.owned("sync_import", job, payload=forged)
                        raise AssertionError("SQL accepted unsupported PDF value")
                    except MappingFailure:
                        pass
                    with cluster.admin() as c:
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.pdf_interpretations"
                            ).fetchone()[0]
                            == 0
                        )
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.analysis_results"
                            ).fetchone()[0]
                            == 0
                        )
                    assert sync.owned("sync_import", job, payload=output)
                    assert sync.owned("sync_import", job, payload=output)
                    promotion = sync.call("business_claim")
                    assert promotion and promotion["request_id"] == job["request_id"]
                    # Inject failure after the first artifact/reference insertion.
                    # The guarded transaction must roll back the entire adoption.
                    with cluster.admin() as c:
                        c.execute(
                            "CREATE FUNCTION app.fail_pdf_adoption_probe() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF EXISTS(SELECT 1 FROM app.analysis_pdf_interpretations WHERE result_id=NEW.result_id) THEN RAISE EXCEPTION 'injected partial adoption failure'; END IF; RETURN NEW; END $$"
                        )
                        c.execute(
                            "CREATE TRIGGER fail_pdf_adoption_probe BEFORE INSERT ON app.analysis_pdf_interpretations FOR EACH ROW EXECUTE FUNCTION app.fail_pdf_adoption_probe()"
                        )
                    try:
                        sync.owned(
                            "business_promote",
                            promotion,
                            fingerprint=promotion["fingerprint"],
                        )
                        raise AssertionError("partial-write probe did not fire")
                    except Exception as exc:
                        assert "injected partial adoption failure" in str(exc)
                    finally:
                        with cluster.admin() as c:
                            c.execute(
                                "DROP TRIGGER fail_pdf_adoption_probe ON app.analysis_pdf_interpretations"
                            )
                            c.execute("DROP FUNCTION app.fail_pdf_adoption_probe()")
                    with cluster.admin() as c:
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.pdf_interpretations"
                            ).fetchone()[0]
                            == 0
                        )
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.analysis_results"
                            ).fetchone()[0]
                            == 0
                        )
                    adopted = sync.owned(
                        "business_promote",
                        promotion,
                        fingerprint=promotion["fingerprint"],
                    )
                    assert (
                        adopted["disposition"] == "accepted"
                        and adopted["outcome"] == "awaiting_review"
                    )
                    assert (
                        sync.owned(
                            "business_promote",
                            promotion,
                            fingerprint=promotion["fingerprint"],
                        )
                        == adopted
                    )
                    with cluster.admin() as c:
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.pdf_interpretations"
                            ).fetchone()[0]
                            == 2
                        )
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.analysis_pdf_interpretations"
                            ).fetchone()[0]
                            == 2
                        )
                        unchanged = c.execute(
                            "SELECT invoice_number,invoice_total,revision FROM app.case_revisions WHERE case_id=%s",
                            (envelope.request.case_id,),
                        ).fetchone()
                        assert unchanged == (None, None, 1)
                    accepted_casebase = (
                        f"/api/v1/organizations/{org}/cases/{envelope.request.case_id}"
                    )
                    accepted_detail = client.get(accepted_casebase)
                    assert accepted_detail.status_code == 200, accepted_detail.text
                    assert accepted_detail.json()["invoice_number"] == "INV-1"
                    assert (
                        accepted_detail.json()["lines"]["items"][0]["quantity"] == "2"
                    )
                    extracted_page = client.get(
                        accepted_casebase + "/extraction?limit=100"
                    )
                    assert extracted_page.status_code == 200, extracted_page.text
                    inspected = extracted_page.json()
                    assert (
                        inspected["metadata"]["state"] == "completed"
                        and inspected["metadata"]["current"]
                    )
                    assert (
                        inspected["metadata"]["recorded_call_count"] == 1
                        and inspected["metadata"]["input_tokens"] == 100
                    )
                    invoice_field = next(
                        f
                        for f in inspected["items"]
                        if f["field_path"] == "header.invoice_number"
                    )
                    assert (
                        invoice_field["value"]
                        == invoice_field["original_value"]
                        == "INV-1"
                        and invoice_field["method"] == "openai"
                    )
                    citation = invoice_field["citations"][0]
                    assert citation["page"] == 1 and citation["text_preview"] == "INV-1"
                    assert client.get(citation["text_url"]).json()["text"] == "INV-1"
                    content = client.get(citation["content_url"])
                    assert (
                        content.status_code == 200
                        and hashlib.sha256(content.content).hexdigest()
                        == pdf["content_hash"]
                    ), content.text[:500]
                    assert client.get(pending_cursor_url).status_code == 409
                    queue = client.get(
                        f"/api/v1/organizations/{org}/cases?supplier_id=SUP-1&q=INV-1"
                    )
                    assert queue.status_code == 200 and any(
                        r["id"] == str(envelope.request.case_id)
                        for r in queue.json()["items"]
                    ), queue.text
                    stale_job = sync.claim()
                    assert stale_job and stale_job["request_id"] != job["request_id"]
                    stale_envelope = hydrate(
                        sync.owned("sync_sources", stale_job), root, integrated=True
                    )
                    assert sync.owned(
                        "sync_freeze",
                        stale_job,
                        payload=stale_envelope.model_dump(mode="json"),
                    )
                    stale_output = replay_pdf(stale_envelope)
                    validate_result(stale_output, stale_envelope)
                    print(
                        "PASS independent PDF acceptance, SQL support rejection, atomic rollback, immutable interpretation adoption and equal replay",
                        flush=True,
                    )
                    print(
                        "PASS restricted PDF-byte hydration, frozen replay, preparation tampering denial and revoked evidence authority",
                        flush=True,
                    )
                finally:
                    sync.close()
                # A new owner command has a new generation, but keeps source/revision.
                case = str(envelope.request.case_id)
                casebase = f"/api/v1/organizations/{org}/cases/{case}"
                ready = client.get(casebase + "/analysis-readiness").json()
                rerun = dict(
                    ready["configuration"],
                    expected_context_generation=ready["expected_context_generation"],
                    expected_case_version=ready["expected_case_version"],
                )
                rerun_result = client.post(
                    casebase + "/analysis",
                    json=rerun,
                    headers=dict(headers, **{"Idempotency-Key": "owner-rerun"}),
                )
                assert rerun_result.status_code == 202, rerun_result.text
                with cluster.admin() as c:
                    new = c.execute(
                        "SELECT input_payload FROM app.analysis_requests WHERE case_id=%s ORDER BY created_at DESC LIMIT 1",
                        (case,),
                    ).fetchone()[0]
                    assert (
                        new["extraction_generation"]
                        == rerun_result.json()["id"]
                        != receipt["id"]
                    )
                    assert new["input_revision"] == "1"
                    assert (
                        fingerprint(new)
                        == c.execute(
                            "SELECT input_fingerprint FROM app.analysis_requests WHERE id=%s",
                            (new["request_id"],),
                        ).fetchone()[0]
                    )
                # Pending fields are corrected under owner authority, not adopted
                # as provider extraction. Source references stay bound to this case.
                sources = client.get(casebase + "/correction-sources?field=po_number")
                assert sources.status_code == 200, sources.text
                choices = sources.json()["items"]
                assert choices and all(
                    x["location_kind"] == "pdf"
                    and x["page"] == 1
                    and x["record_number"] is None
                    and x["purpose"] == "prepared_region"
                    for x in choices
                )
                correction = dict(
                    expected_case_version=sources.json()["context"]["case_version"],
                    idempotency_key="pdf-correction",
                    rationale="Owner verified the synthetic purchase-order reference.",
                    fields=[
                        dict(
                            field="po_number",
                            replacement_raw="PO-CORRECTED",
                            citation_ids=[choices[0]["id"]],
                        )
                    ],
                    links=[],
                )
                corrected = client.post(
                    casebase + "/corrections", json=correction, headers=headers
                )
                assert corrected.status_code == 200, corrected.text
                assert corrected.json()["input_revision"] == "2"
                repeated = client.post(
                    casebase + "/corrections", json=correction, headers=headers
                )
                assert (
                    repeated.status_code == 200 and repeated.json() == corrected.json()
                ), repeated.text
                stale_correction = client.post(
                    casebase + "/corrections",
                    json=dict(correction, idempotency_key="stale-correction"),
                    headers=headers,
                )
                assert stale_correction.status_code == 409, stale_correction.text
                with cluster.admin() as c:
                    assert all(
                        r[0]["case_input"]["header"]["po_number"] is None
                        for r in c.execute(
                            "SELECT input_payload FROM app.analysis_requests WHERE case_id=%s",
                            (case,),
                        )
                    )
                    assert (
                        c.execute(
                            "SELECT r.po_number FROM app.cases c JOIN app.case_revisions r ON r.organization_id=c.organization_id AND r.case_id=c.id AND r.revision=c.input_revision WHERE c.id=%s",
                            (case,),
                        ).fetchone()[0]
                        == "PO-CORRECTED"
                    )
                corrected_page = client.get(casebase + "/extraction?limit=100")
                assert corrected_page.status_code == 200, corrected_page.text
                corrected_field = next(
                    f
                    for f in corrected_page.json()["items"]
                    if f["field_path"] == "header.po_number"
                )
                assert (
                    corrected_field["value"] == "PO-CORRECTED"
                    and corrected_field["original_value"] == "PO-1"
                    and corrected_field["method"] == "correction"
                    and corrected_field["correction_id"]
                )
                assert not corrected_page.json()["metadata"]["current"]
                corrected_detail = client.get(casebase)
                assert corrected_detail.json()["po_number"] == "PO-CORRECTED"
                assert corrected_detail.json()["invoice_number"] == "INV-1"
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                        (org,),
                    )
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.document_validations SET validated_hash=%s WHERE document_id=%s",
                        ("0" * 64, corrected_page.json()["metadata"]["document_id"]),
                    )
                denied_content = client.get(
                    corrected_page.json()["metadata"]["content_url"]
                )
                assert denied_content.status_code in {403, 404, 409}, (
                    denied_content.text
                )
                stale_detail = client.get(casebase)
                assert (
                    stale_detail.status_code == 200
                    and stale_detail.json()["state"]["analysis_freshness"] == "stale"
                ), stale_detail.text
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                        (org,),
                    )
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.document_validations SET validated_hash=%s WHERE document_id=%s",
                        (
                            pdf["content_hash"],
                            corrected_page.json()["metadata"]["document_id"],
                        ),
                    )
                print(
                    "PASS pending/accepted/corrected PDF reads, exact page/text, bounded cursor fencing, queue filters and current content authority",
                    flush=True,
                )
                # The late second result must retain history without overwriting
                # the new correction/context or mutating reusable interpretations.
                late = SyncStore(str(sync_profile))
                try:
                    assert late.owned("sync_import", stale_job, payload=stale_output)
                    late_promotion = late.call("business_claim")
                    assert (
                        late_promotion
                        and late_promotion["request_id"] == stale_job["request_id"]
                    )
                    historical = late.owned(
                        "business_promote",
                        late_promotion,
                        fingerprint=late_promotion["fingerprint"],
                    )
                    assert historical["disposition"] == "historical"
                    with cluster.admin() as c:
                        assert (
                            c.execute(
                                "SELECT count(*) FROM app.pdf_interpretations"
                            ).fetchone()[0]
                            == 2
                        )
                        assert (
                            c.execute(
                                "SELECT accepted_result_id FROM app.cases WHERE id=%s",
                                (stale_envelope.request.case_id,),
                            ).fetchone()[0]
                            is None
                        )
                    print(
                        "PASS late PDF output remains historical after owner correction, preserving immutable cached interpretations",
                        flush=True,
                    )
                finally:
                    late.close()
                # A genuine missing tax has only a clearly typed document anchor.
                missing = dict(pdf)
                missing_raw = (
                    ROOT / "agentic-workflow/examples/extraction/five-missing-tax.pdf"
                ).read_bytes()
                missing["content"] = base64.b64encode(missing_raw).decode()
                missing["content_hash"] = hashlib.sha256(missing_raw).hexdigest()
                missing["preparation"] = json.loads(
                    (ROOT / "backend/tests/fixtures/pdf-preparations.json").read_text()
                )["five-missing-tax"]
                missing["preparation_fingerprint"] = fingerprint(missing["preparation"])
                missing_batch, missing_docs = fixture(1, missing)
                prepare(missing_docs)
                missing_base = f"/api/v1/organizations/{org}/batches/{missing_batch}"
                missing_ready = client.get(missing_base + "/analysis-readiness").json()
                missing_start = client.post(
                    missing_base + "/analysis",
                    json=dict(
                        missing_ready["configuration"],
                        expected_context_generation=missing_ready[
                            "expected_context_generation"
                        ],
                    ),
                    headers=dict(headers, **{"Idempotency-Key": "missing-start"}),
                )
                assert missing_start.status_code == 202, missing_start.text
                missing_case = client.get(missing_start.json()["requests_url"]).json()[
                    "items"
                ][0]["case_id"]
                missing_casebase = f"/api/v1/organizations/{org}/cases/{missing_case}"
                tax = client.get(missing_casebase + "/correction-sources?field=tax")
                assert tax.status_code == 200, tax.text
                assert tax.json()["items"][0]["purpose"] == "document_anchor"
                assert (
                    tax.json()["items"][0]["value"]
                    == missing["preparation"]["regions"][0]["text"]
                )
                wrong = dict(
                    expected_case_version=tax.json()["context"]["case_version"],
                    idempotency_key="wrong-case",
                    rationale="Synthetic scope rejection check",
                    fields=[
                        dict(
                            field="tax",
                            replacement_raw="0",
                            citation_ids=[choices[0]["id"]],
                        )
                    ],
                    links=[],
                )
                rejected = client.post(
                    missing_casebase + "/corrections", json=wrong, headers=headers
                )
                assert rejected.status_code == 422, rejected.text
                valid = dict(
                    wrong,
                    idempotency_key="missing-tax",
                    fields=[
                        dict(
                            field="tax",
                            replacement_raw="0",
                            citation_ids=[tax.json()["items"][0]["id"]],
                        )
                    ],
                )
                accepted = client.post(
                    missing_casebase + "/corrections", json=valid, headers=headers
                )
                assert accepted.status_code == 200, accepted.text
                lines = client.get(missing_casebase + "/lines?limit=100").json()[
                    "items"
                ]
                assert len(lines) == 5
                first_line, second_line = lines[0]["line_id"], lines[1]["line_id"]
                first_sources = client.get(
                    missing_casebase
                    + f"/correction-sources?field=quantity&line_id={first_line}"
                ).json()
                second_sources = client.get(
                    missing_casebase
                    + f"/correction-sources?field=quantity&line_id={second_line}"
                ).json()
                bad_line = dict(
                    expected_case_version=first_sources["context"]["case_version"],
                    idempotency_key="wrong-line",
                    rationale="Synthetic line-scope check",
                    fields=[
                        dict(
                            line_id=first_line,
                            field="quantity",
                            replacement_raw="3",
                            citation_ids=[second_sources["items"][0]["id"]],
                        )
                    ],
                    links=[],
                )
                line_rejected = client.post(
                    missing_casebase + "/corrections", json=bad_line, headers=headers
                )
                assert line_rejected.status_code == 422, line_rejected.text
                good_line = dict(
                    bad_line,
                    idempotency_key="quantity-correction",
                    fields=[
                        dict(
                            line_id=first_line,
                            field="quantity",
                            replacement_raw="3",
                            citation_ids=[first_sources["items"][0]["id"]],
                        )
                    ],
                )
                line_accepted = client.post(
                    missing_casebase + "/corrections", json=good_line, headers=headers
                )
                assert line_accepted.status_code == 200, line_accepted.text
                assert line_accepted.json()["input_revision"] == "3"
                capability(False)
                unavailable = client.get(casebase + "/analysis-readiness").json()
                assert (
                    not unavailable["allowed"]
                    and "pdf_extraction_unavailable" in unavailable["reason_codes"]
                )
            print(
                "PASS real owner HTTP PDF readiness, capability denial, pending identities, exact replay, injection rejection and explicit rerun generation and scoped pending-field corrections; zero provider calls",
                flush=True,
            )
    finally:
        engine.dispose()


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url())
        run(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
