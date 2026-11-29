"""Owned real application admission/freeze/import; source-replayed offline producer."""

import hashlib
import json
import subprocess
import sys
import tempfile
import threading
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4, uuid5

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
from sqlalchemy import create_engine, text
from src import intake
from src.analysis_models import Command
from src.analysis_policy import install
from src.analysis_requests import readiness, submit
from src.authorization import AccessDenied, Principal
from src.business_policy import validate
from src.case_corrections import apply as correct
from src.config import Settings
from src.contracts.business_transport import canonical, fingerprint
from src.contracts.large_csv import BatchOutcome
from src.correction_models import CorrectionCommand
from src.csv_projection import project
from src.csv_sync import hydrate
from src.structured_evidence import records
from src.sync_mapping import MappingFailure
from src.sync_store import SyncStore

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_validation import seed


@contextmanager
def renewed(store, job):
    stopped = threading.Event()

    def heartbeat():
        while not stopped.wait(5):
            try:
                if not store.owned("sync_renew", job):
                    return
            except Exception:  # noqa: BLE001
                return

    thread = threading.Thread(target=heartbeat, daemon=True)
    thread.start()
    try:
        yield
    finally:
        stopped.set()
        thread.join(timeout=15)


def run(cluster, root, *, count=100):
    org, _ = seed(cluster)
    with cluster.admin() as c:
        uid = c.execute(
            "SELECT created_by FROM app.batches WHERE organization_id=%s", (org,)
        ).fetchone()[0]
        c.execute(
            "INSERT INTO app.memberships(id,organization_id,user_id,role) VALUES(%s,%s,%s,'owner')",
            (uuid4(), org, uid),
        )
    principal = Principal(uid, org, "owner")
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)

    def call(fn):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                ),
                {"org": str(org), "uid": str(uid)},
            )
            return fn(c)

    operator = create_engine(cluster.target.url("app_migration"), hide_parameters=True)
    with operator.begin() as c:
        install(c, org)
    operator.dispose()
    profile = root / "sync.json"
    profile.write_text(
        json.dumps(
            dict(
                host=cluster.target.host,
                port=cluster.target.port,
                database=cluster.target.database,
                capability="sync",
                **cluster.target.credentials["sync"],
            )
        )
    )
    profile.chmod(0o600)
    store = SyncStore(profile)
    settings = Settings(_env_file=None, large_csv_enabled=True)
    try:
        batch = call(lambda c: intake.create(c, principal, "Large CSV verification"))[
            "id"
        ]
        attempt = call(lambda c: intake.reserve(c, principal, batch, "large-upload"))
        files, payloads = [], {}
        for path in sorted(
            (ROOT / "output/openai-demo/large-100-invoices").glob("*.csv")
        ):
            data = path.read_bytes()
            if path.name == "invoice.csv" and count < 100:
                data = b"".join(data.splitlines(keepends=True)[: count + 1])
            doc = uuid4()
            digest = hashlib.sha256(data).hexdigest()
            files.append(
                {
                    "id": str(doc),
                    "filename": path.name,
                    "media_type": "text/csv",
                    "byte_count": len(data),
                    "content_hash": digest,
                }
            )
            payloads[str(doc)] = data
        assert len(files) == 4
        call(lambda c: intake.admit(c, principal, attempt, files, uuid4()))
        for file in files:
            doc = file["id"]
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.documents SET state='validated' WHERE id=%s", (doc,)
                )
                c.execute(
                    "INSERT INTO app.document_validations(document_id,organization_id,state,detected_profile,validated_hash) VALUES(%s,%s,'succeeded','csv',%s)",
                    (doc, org, file["content_hash"]),
                )
            claim = call(lambda c: c.scalar(text("SELECT app.claim_normalization()")))
            assert claim and claim["document_id"] == doc

            def normalize(c, doc=doc, claim=claim):
                c.exec_driver_sql(
                    "CREATE TEMP TABLE normalization_output(ordinal integer,payload jsonb) ON COMMIT DROP"
                )
                c.exec_driver_sql(
                    "GRANT SELECT ON pg_temp.normalization_output TO xs_gate"
                )
                for i, row in enumerate(records(payloads[doc], "csv")):
                    c.execute(
                        text(
                            "INSERT INTO pg_temp.normalization_output VALUES(:i,CAST(:p AS jsonb))"
                        ),
                        {"i": i, "p": json.dumps(row)},
                    )
                return c.scalar(
                    text("SELECT app.publish_normalization(:org,:doc,:token)"),
                    {"org": org, "doc": doc, "token": claim["claim_token"]},
                )

            assert call(normalize)
        assert "receipt" in call(
            lambda c: intake.finalize(
                c, principal, batch, "final", list(payloads), [], uuid4()
            )
        )
        unavailable = call(lambda c: readiness(c, principal, batch, settings=settings))
        assert (
            not unavailable["allowed"]
            and "csv_worker_unavailable" in unavailable["reason_codes"]
        )
        store.call("csv_capability_heartbeat", worker=uuid4(), available=True)
        ready = call(lambda c: readiness(c, principal, batch, settings=settings))
        assert (
            ready["allowed"]
            and ready["invoice_count"] == count
            and ready["invoice_limit"] == 100
        ), ready["reason_codes"]
        cmd = Command.model_validate(
            dict(
                ready["configuration"],
                expected_context_generation=ready["expected_context_generation"],
            )
        )
        # Admission repeats capability and version checks after a ready read.
        for changed, expected in [
            (
                cmd.model_copy(update={"expected_context_generation": "999"}),
                "version_conflict",
            ),
            (cmd, "batch_not_ready"),
        ]:
            if expected == "batch_not_ready":
                with cluster.admin() as c:
                    c.execute("UPDATE app.csv_capabilities SET available=false")
            try:
                call(
                    lambda c, expected=expected, changed=changed: submit(
                        c, principal, batch, None, "race-" + expected, changed, settings
                    )
                )
                raise AssertionError("stale admission accepted")
            except AccessDenied as denied:
                assert denied.code == expected
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT count(*) FROM app.analysis_requests WHERE organization_id=%s",
                    (org,),
                ).fetchone()[0]
                == 0
            )
        store.call("csv_capability_heartbeat", worker=uuid4(), available=True)
        receipt = call(
            lambda c: submit(c, principal, batch, None, "large-analysis", cmd, settings)
        )
        assert receipt["request_count"] == count
        envelopes = {}
        producer = None
        for _ in range(count):
            job = store.claim()
            assert job is not None
            job["_csv"] = True
            if not envelopes:
                assert (
                    3599
                    <= (
                        datetime.fromisoformat(job["deadline"])
                        - datetime.fromisoformat(job["started_at"])
                    ).total_seconds()
                    < 3601
                )
                token = uuid4()
                with cluster.admin() as c:
                    c.execute(
                        "UPDATE app.sync_jobs SET generation=4,lease_token=%s WHERE request_id=%s",
                        (token, job["request_id"]),
                    )
                job.update(generation=4, lease_token=str(token))
            with renewed(store, job):
                source = store.owned("sync_sources", job)
                # Materialize only synthetic files under the admitted private keys.
                for doc in source.get("documents", []):
                    path = root / doc["storage_key"]
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(payloads[str(doc["document_id"])])
                    path.chmod(0o600)
                envelope = hydrate(source, str(root))
                assert store.owned(
                    "sync_freeze",
                    job,
                    payload={
                        "envelope": envelope.model_dump(mode="json"),
                        "parent": envelope.parent.model_dump(mode="json"),
                    },
                )
                if not envelopes:
                    workflow_job = uuid5(
                        envelope.parent.snapshot_id,
                        "large-csv:" + envelope.parent_fingerprint,
                    )
                    assert store.owned("sync_observe", job, workflow_job=workflow_job)
                    progress = {
                        "request_id": job["request_id"],
                        "job_id": str(workflow_job),
                        "organization_id": str(org),
                        "case_id": str(envelope.request.case_id),
                        "envelope_fingerprint": fingerprint(envelope),
                        "progress_version": "stage-observation-v1",
                        "attempt_generation": 4,
                        "sequence": 1,
                        "last_progress_at": datetime.now(UTC).isoformat(),
                        "stages": [
                            {
                                "stage": "matching",
                                "state": "running",
                                "unit": "requests",
                                "total": 1,
                                "running": 1,
                                "completed": 0,
                                "failed": 0,
                                "queued": 0,
                            }
                        ],
                    }
                    assert store.owned("sync_progress", job, payload=progress)
                    try:
                        store.owned(
                            "sync_progress",
                            job,
                            payload=dict(progress, attempt_generation=3),
                        )
                        raise AssertionError("mismatched progress generation accepted")
                    except MappingFailure as denied:
                        assert denied.code == "workflow_integrity_conflict"
                if producer is None:
                    parent_path = root / "parent.json"
                    parent_path.write_text(canonical(envelope.parent))
                    parent_path.chmod(0o600)
                    raw = subprocess.check_output(
                        [
                            str(ROOT / "agentic-workflow/.venv/bin/python"),
                            "-m",
                            "tests.large_csv.export_consumer_fixture",
                            "--parent",
                            str(parent_path),
                        ],
                        cwd=ROOT / "agentic-workflow",
                        text=True,
                        timeout=180,
                    )
                    producer = BatchOutcome.model_validate_json(
                        canonical(json.loads(raw)["outcome"])
                    )
                result = project(producer, envelope)
                validate(result, envelope)
                if not envelopes:
                    wrong = dict(job, lease_token=str(uuid4()))
                    assert not store.owned(
                        "sync_import", wrong, payload=result.model_dump(mode="json")
                    )
                assert store.owned(
                    "sync_import", job, payload=result.model_dump(mode="json")
                )
                if not envelopes:
                    with cluster.admin() as c:
                        stored = c.execute(
                            "SELECT fingerprint FROM app.sync_results WHERE request_id=%s",
                            (job["request_id"],),
                        ).fetchone()[0]
                    assert stored == fingerprint(result)
                    assert store.owned(
                        "sync_import", job, payload=result.model_dump(mode="json")
                    )
                envelopes[job["request_id"]] = envelope
                if len(envelopes) % 20 == 0:
                    print("CSV app imported", len(envelopes), flush=True)
        for index in range(count):
            promotion = store.call("business_claim")
            assert promotion is not None
            assert promotion["parent"] is not None
            result = store.owned(
                "business_promote", promotion, fingerprint=promotion["fingerprint"]
            )
            assert result["disposition"] == "accepted"
            if (index + 1) % 20 == 0:
                print("CSV app promoted", index + 1, flush=True)
        with cluster.admin() as c:
            outcomes = dict(
                c.execute(
                    "SELECT last_accepted_outcome,count(*) FROM app.cases WHERE organization_id=%s GROUP BY last_accepted_outcome",
                    (org,),
                ).fetchall()
            )
            assert outcomes == {
                k: v
                for k, v in {
                    "auto_cleared": count - count // 10,
                    "awaiting_review": count // 10,
                }.items()
                if v
            }, outcomes
            assert (
                c.execute("SELECT count(*) FROM app.csv_parent_envelopes").fetchone()[0]
                == 1
            )
        print(
            f"PASS CSV application: {count} actual CSV invoices, capability admission, one frozen parent, per-case policy/import/promotion; zero provider calls"
        )
        first_request, retained = next(iter(envelopes.items()))
        with cluster.admin() as c:
            payload, frame = c.execute(
                "SELECT a.payload,e.payload FROM app.analysis_results a JOIN app.sync_envelopes e ON e.request_id=a.request_id WHERE a.request_id=%s",
                (first_request,),
            ).fetchone()
            assert c.execute(
                "SELECT app.business_complete(%s::jsonb,%s::jsonb)",
                (json.dumps(payload), json.dumps(frame)),
            ).fetchone()[0]
            forged = dict(
                payload,
                checks=[
                    item
                    for item in payload["checks"]
                    if not (
                        item["scope"] == "invoice"
                        and item["subject"] == str(retained.request.case_id)
                        and item["check_type"] == "record_structure"
                    )
                ],
            )
            assert len(forged["checks"]) == len(payload["checks"]) - 1
            assert not c.execute(
                "SELECT app.business_complete(%s::jsonb,%s::jsonb)",
                (json.dumps(forged), json.dumps(frame)),
            ).fetchone()[0]
        current = lambda c: c.scalar(
            text("SELECT app.business_current(:org,:case)"),
            {"org": org, "case": retained.request.case_id},
        )
        assert call(current)
        with cluster.admin() as c:
            selection = c.execute(
                "SELECT to_jsonb(s) FROM app.analysis_selections s WHERE organization_id=%s",
                (org,),
            ).fetchone()[0]
            c.execute(
                "DELETE FROM app.analysis_selections WHERE organization_id=%s", (org,)
            )
        assert not call(current), (
            "immutable completeness must not bypass mutable policy currentness"
        )
        with cluster.admin() as c:
            c.execute(
                "INSERT INTO app.analysis_selections SELECT * FROM jsonb_populate_record(NULL::app.analysis_selections,%s::jsonb)",
                (json.dumps(selection),),
            )
        assert call(current)
        print(
            "PASS CSV readback: exact published proof reuse, missing-check denial and current-policy revocation/restore",
            flush=True,
        )
        if "--stale" in sys.argv:
            with cluster.admin() as c:
                case, version, accepted = c.execute(
                    "SELECT id,version,accepted_result_id FROM app.cases WHERE organization_id=%s ORDER BY id LIMIT 1",
                    (org,),
                ).fetchone()
            store.call("csv_capability_heartbeat", worker=uuid4(), available=True)
            ready = call(lambda c: readiness(c, principal, batch, case, settings))
            cmd = Command.model_validate(
                dict(
                    ready["configuration"],
                    expected_context_generation=ready["expected_context_generation"],
                    expected_case_version=str(version),
                )
            )
            settings.large_csv_enabled = False
            blocked = call(lambda c: readiness(c, principal, batch, case, settings))
            assert (
                not blocked["allowed"]
                and "csv_worker_unavailable" in blocked["reason_codes"]
            )
            try:
                call(
                    lambda c: submit(
                        c, principal, batch, case, "disabled-rerun", cmd, settings
                    )
                )
                raise AssertionError("disabled CSV admission accepted")
            except AccessDenied as denied:
                assert denied.code == "dependency_unavailable"
            first_request, retained = next(iter(envelopes.items()))
            assert call(
                lambda c: c.scalar(
                    text("SELECT app.csv_history_parent(:org,:case,:run)"),
                    {
                        "org": org,
                        "case": retained.request.case_id,
                        "run": first_request,
                    },
                )
            )
            settings.large_csv_enabled = True
            rerun = call(
                lambda c: submit(
                    c, principal, batch, case, "stale-rerun", cmd, settings
                )
            )
            assert rerun["request_count"] == 1
            job = store.claim()
            assert job
            job["_csv"] = True
            with renewed(store, job):
                envelope = hydrate(store.owned("sync_sources", job), str(root))
                assert store.owned(
                    "sync_freeze",
                    job,
                    payload={
                        "envelope": envelope.model_dump(mode="json"),
                        "parent": envelope.parent.model_dump(mode="json"),
                    },
                )
                parent_path.write_text(canonical(envelope.parent))
                raw = subprocess.check_output(
                    [
                        str(ROOT / "agentic-workflow/.venv/bin/python"),
                        "-m",
                        "tests.large_csv.export_consumer_fixture",
                        "--parent",
                        str(parent_path),
                    ],
                    cwd=ROOT / "agentic-workflow",
                    text=True,
                    timeout=180,
                )
                result = project(
                    BatchOutcome.model_validate_json(
                        canonical(json.loads(raw)["outcome"])
                    ),
                    envelope,
                )
                validate(result, envelope)
                with cluster.admin() as c:
                    revision, version = c.execute(
                        "SELECT r.id,c.version FROM app.cases c JOIN app.case_revisions r ON r.organization_id=c.organization_id AND r.case_id=c.id AND r.revision=c.input_revision WHERE c.id=%s",
                        (case,),
                    ).fetchone()
                    citation = c.execute(
                        "SELECT id FROM app.field_provenance WHERE organization_id=%s AND case_revision_id=%s AND field_path='shipping' AND document_id IS NOT NULL LIMIT 1",
                        (org, revision),
                    ).fetchone()[0]
                correction = CorrectionCommand.model_validate(
                    {
                        "expected_case_version": str(version),
                        "idempotency_key": "stale-correction",
                        "rationale": "Verify a correction racing a frozen result",
                        "fields": [
                            {
                                "field": "shipping",
                                "replacement_raw": "1",
                                "citation_ids": [citation],
                            }
                        ],
                    }
                )
                call(lambda c: correct(c, principal, case, correction))
                assert store.owned(
                    "sync_import", job, payload=result.model_dump(mode="json")
                )
            promotion = store.call("business_claim")
            assert promotion
            disposition = store.owned(
                "business_promote", promotion, fingerprint=promotion["fingerprint"]
            )
            assert disposition["disposition"] == "historical", disposition
            with cluster.admin() as c:
                current, stale = c.execute(
                    "SELECT accepted_result_id,accepted_is_stale FROM app.cases WHERE id=%s",
                    (case,),
                ).fetchone()
                assert current == accepted and stale is True
            print(
                "PASS CSV stale correction: case-only frozen context imports historically without replacing the accepted result",
                flush=True,
            )
    finally:
        store.close()
        engine.dispose()


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url())
        with tempfile.TemporaryDirectory(prefix="xs-csv-app-") as temp:
            run(
                cluster, Path(temp).resolve(), count=4 if "--small" in sys.argv else 100
            )
    finally:
        cluster.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        import traceback

        with tempfile.NamedTemporaryFile(
            mode="w", prefix="csv-app-failure-", suffix=".log", delete=False
        ) as diagnostic:
            diagnostic.write(traceback.format_exc())
            print(
                "FAIL CSV application:",
                type(exc).__name__,
                "private diagnostic:",
                diagnostic.name,
            )
        raise SystemExit(1) from None
