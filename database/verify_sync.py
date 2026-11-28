"""039 acceptance using only harness-owned PostgreSQL and an explicit contract peer."""

# SQL statements remain intact for review.
# ruff: noqa: E501

import asyncio
import copy
import json
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from uuid import UUID, uuid4

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_analysis_requests import run


def verify(cluster, client, principal, fixture, source_bytes):
    import httpx
    from src.contracts.business_transport import canonical, fingerprint, shared_check_id
    from src.sync_mapping import MappingFailure, hydrate, validate_result
    from src.sync_store import SyncStore
    from src.sync_worker import SyncWorker

    batch, doc = fixture(2)
    base = f"/api/v1/organizations/{principal.organization_id}/batches/{batch}"
    ready = client.get(base + "/analysis-readiness").json()
    with cluster.admin() as c:
        proof = c.execute("SELECT 1").fetchone()
        assert proof == (1,)
    # Reuse the existing authorized real 038 command rather than fabricate requests.
    from sqlalchemy import create_engine, text
    from src.analysis_models import Command
    from src.analysis_requests import submit
    from src.config import Settings

    engine = create_engine(cluster.target.url("app"), hide_parameters=True)
    try:
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                ),
                dict(org=str(principal.organization_id), uid=str(principal.user_id)),
            )
            receipt = submit(
                c,
                principal,
                batch,
                None,
                "sync-039",
                Command.model_validate(
                    {
                        **ready["configuration"],
                        "expected_context_generation": ready[
                            "expected_context_generation"
                        ],
                    }
                ),
                Settings(_env_file=None),
            )
    finally:
        engine.dispose()
    with cluster.admin() as c:
        requests = [
            str(r[0])
            for r in c.execute(
                "SELECT id FROM app.analysis_requests WHERE batch_id=%s ORDER BY id",
                (batch,),
            ).fetchall()
        ]
        # Earlier 038 scenarios retain their deliveries. Do not claim or change them.
        c.execute(
            "INSERT INTO app.sync_jobs(request_id,organization_id) SELECT id,organization_id FROM app.analysis_requests ON CONFLICT DO NOTHING"
        )
        c.execute(
            "UPDATE app.sync_jobs SET next_attempt_at=now()+interval '1 day' WHERE request_id<>ALL(%s::uuid[])",
            (requests,),
        )
    with tempfile.TemporaryDirectory(prefix="xs039-") as folder:
        root = Path(folder).resolve()
        profile = root / "sync.json"
        t = cluster.target
        profile.write_text(
            json.dumps(
                dict(
                    host=t.host,
                    port=t.port,
                    database=t.database,
                    capability="sync",
                    **t.credentials["sync"],
                )
            )
        )
        store = SyncStore(profile)
        try:
            job = store.claim()
            assert job["request_id"] in requests
            with ThreadPoolExecutor(2) as pool:
                competing = list(pool.map(lambda _: store.claim(), range(2)))
            claimed = [value for value in competing if value is not None]
            assert len(claimed) == 1 and claimed[0]["request_id"] != job["request_id"]
            lock = cluster.admin()
            lock.autocommit = False
            try:
                lock.execute(
                    "UPDATE app.sync_jobs SET lease_expires_at=now()-interval '1 second' WHERE request_id=%s",
                    (claimed[0]["request_id"],),
                )
                assert (
                    store.claim() is None
                )  # skip the locked row; do not block or double-claim
                lock.commit()
            finally:
                lock.close()
            source = store.owned("sync_sources", job)
            for d in source["documents"]:
                dest = root / d["storage_key"]
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(source_bytes[d["content_hash"]])
            envelope = hydrate(copy.deepcopy(source), str(root))
            assert (
                len(envelope.context.registry) == 2 and len(envelope.line_sources) == 2
            )
            assert store.owned(
                "sync_freeze", job, payload=envelope.model_dump(mode="json")
            )
            assert fingerprint(
                hydrate(store.owned("sync_sources", job), str(root))
            ) == fingerprint(envelope)
            req = envelope.request
            result = dict(
                transport_version="durable-business-v1",
                graph_version="business-pipeline-v1",
                request_id=str(req.request_id),
                organization_id=str(req.organization_id),
                batch_id=str(req.batch_id),
                case_id=str(req.case_id),
                case_revision_id=str(req.case_revision_id),
                input_revision=req.input_revision,
                expected_case_version=req.expected_case_version,
                snapshot_id=str(req.snapshot_id),
                context_generation=req.context_generation,
                request_fingerprint=envelope.request_fingerprint,
                envelope_fingerprint=fingerprint(envelope),
                configuration=req.configuration.model_dump(mode="json"),
                checks=[
                    dict(
                        id=str(
                            shared_check_id(
                                req.snapshot_id,
                                req.configuration.rule_set_id,
                                "quantity",
                                "PO-1:1",
                            )
                        ),
                        check_type="quantity",
                        scope="po_line",
                        subject="PO-1:1",
                        participants=[
                            dict(
                                case_id=m["case_id"],
                                line_id=m["lines"][0]["line_id"],
                                role="confirmed",
                            )
                            for m in envelope.context.registry
                        ],
                        execution_state="completed",
                        result="unable_to_evaluate",
                        issue_category="input",
                        compared={"eligible_receipts": None},
                        provenance_ids=["frozen-context"],
                    )
                ],
                provenance=[
                    dict(
                        id="frozen-context",
                        kind="context",
                        value=req.context_fingerprint,
                    )
                ],
                explanations=[],
                model_version=None,
                prompt_version=None,
                production_eligible=False,
            )
            validate_result(result, envelope)
            corruptions = []
            for field, value in (
                ("organization_id", str(uuid4())),
                ("envelope_fingerprint", "0" * 64),
                ("graph_version", "unsupported-v1"),
            ):
                corruptions.append({**result, field: value})
            wrong_participant = copy.deepcopy(result)
            wrong_participant["checks"][0]["participants"][0]["case_id"] = str(uuid4())
            corruptions.append(wrong_participant)
            wrong_execution = copy.deepcopy(result)
            wrong_execution["checks"][0]["execution_state"] = "processing_failed"
            corruptions.append(wrong_execution)
            wrong_citation = copy.deepcopy(result)
            wrong_citation["provenance"].append(
                dict(
                    id="foreign",
                    kind="source",
                    citation=dict(
                        document_id=str(uuid4()),
                        occurrence_id=str(uuid4()),
                        source_record_id=str(uuid4()),
                        content_hash="a" * 64,
                        location={"kind": "csv", "record": 2, "column": "quantity"},
                        text_raw="2",
                    ),
                )
            )
            corruptions.append(wrong_citation)
            for invalid in corruptions:
                try:
                    validate_result(invalid, envelope)
                except ValueError:
                    pass
                else:
                    raise AssertionError("invalid result contract/lineage accepted")
            from src.sync_mapping import map_snapshot

            invalid_lineage = envelope.model_dump(mode="json")
            invalid_lineage["line_sources"] = []
            try:
                map_snapshot(invalid_lineage)
            except MappingFailure:
                pass
            else:
                raise AssertionError("missing source line map accepted")

            bad = {**result, "case_id": str(uuid4())}
            try:
                validate_result(bad, envelope)
            except MappingFailure:
                pass
            else:
                raise AssertionError("foreign result accepted")
            status = dict(
                transport_version="durable-business-v1",
                request_id=str(req.request_id),
                job_id=str(uuid4()),
                organization_id=str(req.organization_id),
                case_id=str(req.case_id),
                envelope_fingerprint=fingerprint(envelope),
                state="completed",
                result=result,
                terminal_error=None,
            )
            assert store.owned("sync_observe", job, workflow_job=UUID(status["job_id"]))
            try:
                store.owned("sync_observe", job, workflow_job=uuid4())
            except MappingFailure:
                pass
            else:
                raise AssertionError("changed workflow job identity accepted")
            seen = []

            def peer(request):
                # Legacy transport has no stage telemetry. Current sync probes
                # this additive endpoint and must retain the completed result.
                if request.url.path.endswith("/progress"):
                    return httpx.Response(404)
                seen.append((request.method, bytes(request.content)))
                assert request.url.path == "/internal/v1/business-runs"
                return httpx.Response(202, json=status)

            async def execute():
                async with httpx.AsyncClient(
                    base_url="http://contract-peer.test",
                    transport=httpx.MockTransport(peer),
                ) as http:
                    worker = SyncWorker(store, http, str(root))
                    await worker.execute(job)

            asyncio.run(execute())
            assert len(seen) == 1 and seen[0][1] == canonical(envelope).encode()
            assert store.owned(
                "sync_import", job, payload=result
            )  # crash-after-commit replay
            altered = copy.deepcopy(result)
            altered["checks"][0]["compared"]["eligible_receipts"] = "123"
            try:
                store.owned("sync_import", job, payload=altered)
            except MappingFailure:
                pass
            else:
                raise AssertionError("different bytes replaced an immutable result")
            with cluster.admin() as c:
                row = c.execute(
                    "SELECT state,disposition FROM app.sync_jobs WHERE request_id=%s",
                    (req.request_id,),
                ).fetchone()
                assert row == ("completed", "stored_unpromoted"), row
                assert c.execute(
                    "SELECT accepted_result_id,last_accepted_outcome FROM app.cases WHERE id=%s",
                    (req.case_id,),
                ).fetchone() == (None, None)
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.sync_results WHERE request_id=%s",
                        (req.request_id,),
                    ).fetchone()[0]
                    == 1
                )
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.case_events WHERE request_id=%s AND event_type='analysis_transport_stored'",
                        (req.request_id,),
                    ).fetchone()[0]
                    == 1
                )
            execution = client.get(
                base + f"/analysis-submissions/{receipt['id']}/execution"
            )
            assert execution.status_code == 200, execution.text
            assert (
                execution.json()["completed"] == 1 and execution.json()["pending"] == 1
            ), execution.text
            details = client.get(
                base
                + f"/analysis-submissions/{receipt['id']}/execution/requests?limit=1"
            )
            assert details.status_code == 200, details.text
            assert len(details.json()["items"]) == 1 and details.json()["next_cursor"]
            assert not any(
                key in details.text
                for key in (
                    "storage_key",
                    "input_payload",
                    "lease_token",
                    "content_hash",
                )
            )
            foreign = client.get(
                f"/api/v1/organizations/{uuid4()}/batches/{batch}/analysis-submissions/{receipt['id']}/execution"
            )
            assert foreign.status_code in (403, 404) and str(batch) not in foreign.text
            second = store.claim()
            assert second["request_id"] != job["request_id"]
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.sync_jobs SET lease_expires_at=now()-interval '1 second' WHERE request_id=%s",
                    (second["request_id"],),
                )
            assert not store.owned("sync_renew", second)
            replacement = store.claim()
            assert (
                replacement["request_id"] == second["request_id"]
                and replacement["generation"] > second["generation"]
            )
            assert not store.owned(
                "sync_transition",
                second,
                state="failed",
                action="submit",
                error="obsolete",
                delay=5,
                count=False,
            )
            # Expiry while waiting for the row lock must be checked after acquisition.
            lock = cluster.admin()
            lock.autocommit = False
            try:
                lock.execute(
                    "UPDATE app.sync_jobs SET lease_expires_at=clock_timestamp()+interval '200 milliseconds' WHERE request_id=%s",
                    (replacement["request_id"],),
                )
                with ThreadPoolExecutor(1) as pool:
                    waiting = pool.submit(store.owned, "sync_renew", replacement)
                    time.sleep(0.3)
                    lock.commit()
                    assert waiting.result(timeout=10) is False
            finally:
                lock.close()
            replacement = store.claim()
            assert replacement["request_id"] == second["request_id"]
            # A new process recovers a lost acceptance with the same canonical input.
            source2 = store.owned("sync_sources", replacement)
            env2 = hydrate(copy.deepcopy(source2), str(root))
            assert store.owned(
                "sync_freeze", replacement, payload=env2.model_dump(mode="json")
            )
            observed = []

            def lost_acceptance(request):
                if request.url.path.endswith("/progress"):
                    return httpx.Response(404)
                observed.append(bytes(request.content))
                if len(observed) == 1:
                    raise httpx.ReadTimeout("lost response")
                return httpx.Response(
                    202,
                    json={
                        **status,
                        "request_id": str(env2.request.request_id),
                        "case_id": str(env2.request.case_id),
                        "envelope_fingerprint": fingerprint(env2),
                        "state": "running",
                        "result": None,
                    },
                )

            async def attempt(j):
                async with httpx.AsyncClient(
                    base_url="http://contract-peer.test",
                    transport=httpx.MockTransport(lost_acceptance),
                ) as http:
                    await SyncWorker(store, http, str(root)).execute(j)

            asyncio.run(attempt(replacement))
            with cluster.admin() as c:
                state, attempts = c.execute(
                    "SELECT state,attempts FROM app.sync_jobs WHERE request_id=%s",
                    (replacement["request_id"],),
                ).fetchone()
                assert (state, attempts) == ("pending", 1)
                c.execute(
                    "UPDATE app.sync_jobs SET next_attempt_at=now() WHERE request_id=%s",
                    (replacement["request_id"],),
                )
            recovered = store.claim()
            asyncio.run(attempt(recovered))
            assert len(observed) == 2 and observed[0] == observed[1]
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.sync_jobs SET next_attempt_at=now() WHERE request_id=%s",
                    (replacement["request_id"],),
                )
                # Represent a newer authoritative edit without altering frozen input.
                c.execute(
                    "UPDATE app.cases SET version=version+1 WHERE id=%s",
                    (env2.request.case_id,),
                )
            polled = store.claim()
            result2 = {
                **result,
                **{
                    k: str(getattr(env2.request, k))
                    for k in ("request_id", "case_id", "case_revision_id")
                },
                "request_fingerprint": env2.request_fingerprint,
                "envelope_fingerprint": fingerprint(env2),
            }
            checked2 = validate_result(result2, env2)
            conflict = checked2.model_dump(mode="json")
            conflict["checks"][0]["compared"]["eligible_receipts"] = "999"
            try:
                store.owned("sync_import", polled, payload=conflict)
            except MappingFailure as exc:
                assert exc.code == "workflow_integrity_conflict"
            else:
                raise AssertionError("conflicting shared finding accepted")
            assert store.owned(
                "sync_import", polled, payload=checked2.model_dump(mode="json")
            )
            with cluster.admin() as c:
                assert (
                    c.execute(
                        "SELECT count(*) FROM app.sync_shared_checks WHERE snapshot_id=%s",
                        (req.snapshot_id,),
                    ).fetchone()[0]
                    == 1
                )

            with cluster.admin() as c:
                assert (
                    c.execute(
                        "SELECT disposition FROM app.sync_jobs WHERE request_id=%s",
                        (polled["request_id"],),
                    ).fetchone()[0]
                    == "historical"
                )
                assert (
                    c.execute(
                        "SELECT accepted_result_id FROM app.cases WHERE id=%s",
                        (env2.request.case_id,),
                    ).fetchone()[0]
                    is None
                )
            # Runtime cannot use the retired business-outcome helper or direct writes.
            from sqlalchemy.exc import DBAPIError

            for sql in (
                "UPDATE app.cases SET processing='completed'",
                "SELECT app.import_result(NULL,NULL,NULL,NULL,NULL,NULL)",
            ):
                try:
                    from src.database import transaction

                    with transaction(store.engine, store.settings) as c:
                        c.exec_driver_sql(sql)
                except DBAPIError:
                    pass
                else:
                    raise AssertionError("sync runtime escaped controlled helpers")
            print(
                "PASS 039 lost-acceptance restart retains bytes/budget, historical late result and runtime outcome isolation",
                flush=True,
            )
            # Real producer with repeated source line numbers and a protected correction.
            from src.case_corrections import apply as correct
            from src.correction_models import CorrectionCommand

            def application(operation):
                engine = create_engine(cluster.target.url("app"), hide_parameters=True)
                try:
                    with engine.begin() as c:
                        c.exec_driver_sql("SET LOCAL ROLE xs_app")
                        c.execute(
                            text(
                                "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                            ),
                            dict(
                                org=str(principal.organization_id),
                                uid=str(principal.user_id),
                            ),
                        )
                        return operation(c)
                finally:
                    engine.dispose()

            batch3, doc3 = fixture(2, repeat_lines=True)
            base3 = (
                f"/api/v1/organizations/{principal.organization_id}/batches/{batch3}"
            )
            ready3 = client.get(base3 + "/analysis-readiness").json()
            application(
                lambda c: submit(
                    c,
                    principal,
                    batch3,
                    None,
                    "repeated-lines",
                    Command.model_validate(
                        {
                            **ready3["configuration"],
                            "expected_context_generation": ready3[
                                "expected_context_generation"
                            ],
                        }
                    ),
                    Settings(_env_file=None),
                )
            )
            with cluster.admin() as c:
                case3, version3 = c.execute(
                    "SELECT id,version FROM app.cases WHERE batch_id=%s", (batch3,)
                ).fetchone()
                citation = c.execute(
                    "SELECT id FROM app.field_provenance WHERE case_revision_id IN(SELECT id FROM app.case_revisions WHERE case_id=%s) AND field_path='po_number' ORDER BY id LIMIT 1",
                    (case3,),
                ).fetchone()[0]
            command = CorrectionCommand.model_validate_json(
                json.dumps(
                    dict(
                        expected_case_version=str(version3),
                        idempotency_key="sync-correction",
                        rationale="Synthetic corrected reference for dispatch lineage",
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
            application(lambda c: correct(c, principal, case3, command))
            casebase = (
                f"/api/v1/organizations/{principal.organization_id}/cases/{case3}"
            )
            readiness3 = client.get(casebase + "/analysis-readiness").json()
            submission3 = application(
                lambda c: submit(
                    c,
                    principal,
                    batch3,
                    case3,
                    "corrected-dispatch",
                    Command.model_validate(
                        {
                            **readiness3["configuration"],
                            "expected_context_generation": readiness3[
                                "expected_context_generation"
                            ],
                            "expected_case_version": readiness3[
                                "expected_case_version"
                            ],
                        }
                    ),
                    Settings(_env_file=None),
                )
            )
            with cluster.admin() as c:
                newest = c.execute(
                    "SELECT request_id FROM app.analysis_submission_requests WHERE submission_id=%s",
                    (submission3["id"],),
                ).fetchone()[0]
                c.execute(
                    "INSERT INTO app.sync_jobs(request_id,organization_id) SELECT id,organization_id FROM app.analysis_requests ON CONFLICT DO NOTHING"
                )
                c.execute(
                    "UPDATE app.sync_jobs SET next_attempt_at=now()+interval '1 day' WHERE state IN ('pending','running') AND request_id<>%s",
                    (newest,),
                )
            corrected_job = store.claim()
            assert corrected_job["request_id"] == str(newest)
            source3 = store.owned("sync_sources", corrected_job)
            for document in source3["documents"]:
                path = root / document["storage_key"]
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(source_bytes[document["content_hash"]])
            corrected = hydrate(copy.deepcopy(source3), str(root))
            assert corrected.request.case_input["header"]["po_number"] == "PO-2"
            assert (
                len(corrected.line_sources) == 2
                and len({x["line_id"] for x in corrected.line_sources}) == 2
            )
            assert any(
                op["replacement_raw"] == "PO-2"
                for cmd in corrected.corrections
                for op in cmd["operations"]
            )
            assert corrected.request.case_input["header"]["tax"] is None
            assert store.owned(
                "sync_freeze", corrected_job, payload=corrected.model_dump(mode="json")
            )
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.organizations SET validation_enabled=false WHERE id=%s",
                    (principal.organization_id,),
                )
            try:
                store.owned("sync_sources", corrected_job)
            except MappingFailure as exc:
                assert exc.code == "evidence_unavailable"
            else:
                raise AssertionError("revoked evidence authority accepted on retry")
            with cluster.admin() as c:
                c.execute(
                    "UPDATE app.organizations SET validation_enabled=true WHERE id=%s",
                    (principal.organization_id,),
                )
            # An explicitly seeded prior accepted outcome must survive a failed unchanged rerun.
            accepted_id = uuid4()
            with cluster.admin() as c:
                c.execute(
                    "INSERT INTO app.analysis_results(id,organization_id,case_id,request_id,payload,result_fingerprint,disposition) VALUES(%s,%s,%s,%s,'{}',%s,'accepted')",
                    (accepted_id, principal.organization_id, case3, newest, "b" * 64),
                )
                c.execute(
                    "UPDATE app.cases SET accepted_result_id=%s,last_accepted_outcome='auto_cleared',accepted_is_stale=false WHERE id=%s",
                    (accepted_id, case3),
                )

            def new_run(key):
                rr = client.get(casebase + "/analysis-readiness").json()
                receipt = application(
                    lambda c: submit(
                        c,
                        principal,
                        batch3,
                        case3,
                        key,
                        Command.model_validate(
                            {
                                **rr["configuration"],
                                "expected_context_generation": rr[
                                    "expected_context_generation"
                                ],
                                "expected_case_version": rr["expected_case_version"],
                            }
                        ),
                        Settings(_env_file=None),
                    )
                )
                with cluster.admin() as c:
                    request_id = c.execute(
                        "SELECT request_id FROM app.analysis_submission_requests WHERE submission_id=%s",
                        (receipt["id"],),
                    ).fetchone()[0]
                    c.execute(
                        "INSERT INTO app.sync_jobs(request_id,organization_id) SELECT id,organization_id FROM app.analysis_requests ON CONFLICT DO NOTHING"
                    )
                    c.execute(
                        "UPDATE app.sync_jobs SET next_attempt_at=now()+interval '1 day' WHERE state IN ('pending','running') AND request_id<>%s",
                        (request_id,),
                    )
                j = store.claim()
                assert j["request_id"] == str(request_id)
                return j

            failure_job = new_run("unchanged-failure")

            async def fail_run():
                async with httpx.AsyncClient(
                    base_url="http://contract-peer.test",
                    transport=httpx.MockTransport(
                        lambda _: httpx.Response(
                            503,
                            json={"error": {"code": "business_pipeline_unavailable"}},
                        )
                    ),
                ) as http:
                    await SyncWorker(store, http, str(root)).execute(failure_job)

            asyncio.run(fail_run())
            with cluster.admin() as c:
                assert (
                    c.execute(
                        "SELECT state FROM app.sync_jobs WHERE request_id=%s",
                        (failure_job["request_id"],),
                    ).fetchone()[0]
                    == "failed"
                )
                assert c.execute(
                    "SELECT accepted_result_id,last_accepted_outcome,accepted_is_stale FROM app.cases WHERE id=%s",
                    (case3,),
                ).fetchone() == (accepted_id, "auto_cleared", False)
            for fault in ("context", "policy", "replacement", "rejection"):
                fenced_job = new_run("fence-" + fault)
                frozen = hydrate(store.owned("sync_sources", fenced_job), str(root))
                assert store.owned(
                    "sync_freeze", fenced_job, payload=frozen.model_dump(mode="json")
                )
                payload = {
                    **result,
                    **{
                        k: str(getattr(frozen.request, k))
                        for k in (
                            "request_id",
                            "case_id",
                            "case_revision_id",
                            "snapshot_id",
                            "input_revision",
                            "expected_case_version",
                            "context_generation",
                        )
                    },
                    "configuration": frozen.request.configuration.model_dump(
                        mode="json"
                    ),
                    "request_fingerprint": frozen.request_fingerprint,
                    "envelope_fingerprint": fingerprint(frozen),
                    "checks": [],
                    "provenance": [],
                }
                payload["batch_id"] = str(frozen.request.batch_id)
                verified = validate_result(payload, frozen)
                with cluster.admin() as c:
                    if fault == "context":
                        c.execute(
                            "UPDATE app.batches SET context_generation=context_generation+1 WHERE id=%s",
                            (batch3,),
                        )
                    elif fault == "policy":
                        c.execute(
                            "DELETE FROM app.analysis_selections WHERE organization_id=%s",
                            (principal.organization_id,),
                        )
                    elif fault == "replacement":
                        c.execute(
                            "UPDATE app.cases SET active_request_id=%s WHERE id=%s",
                            (newest, case3),
                        )
                    else:
                        c.execute(
                            "UPDATE app.cases SET rejected_at=now() WHERE id=%s",
                            (case3,),
                        )
                assert store.owned(
                    "sync_import", fenced_job, payload=verified.model_dump(mode="json")
                )
                with cluster.admin() as c:
                    assert (
                        c.execute(
                            "SELECT disposition FROM app.sync_jobs WHERE request_id=%s",
                            (fenced_job["request_id"],),
                        ).fetchone()[0]
                        == "historical"
                    )
                    assert c.execute(
                        "SELECT accepted_result_id,last_accepted_outcome,accepted_is_stale FROM app.cases WHERE id=%s",
                        (case3,),
                    ).fetchone() == (accepted_id, "auto_cleared", False)
                    if fault == "context":
                        c.execute(
                            "UPDATE app.batches SET context_generation=context_generation-1 WHERE id=%s",
                            (batch3,),
                        )
                    elif fault == "policy":
                        c.execute(
                            "INSERT INTO app.analysis_selections VALUES(%s,%s)",
                            (
                                principal.organization_id,
                                frozen.request.configuration.rule_set_id,
                            ),
                        )
                    elif fault == "replacement":
                        c.execute(
                            "UPDATE app.cases SET active_request_id=%s WHERE id=%s",
                            (fenced_job["request_id"], case3),
                        )
                    else:
                        c.execute(
                            "UPDATE app.cases SET rejected_at=NULL WHERE id=%s",
                            (case3,),
                        )
            print(
                "PASS 039 failed unchanged rerun preserves accepted state; context, policy, replacement and rejection fence imports",
                flush=True,
            )
            print(
                "PASS 039 repeated-line/missing-tax preservation, real correction hydration and replay authority revocation",
                flush=True,
            )
            print(
                "PASS 039 real 038 hydration, frozen retry, contract-peer completion, import replay, unchanged outcome, scoped counts and lease replacement",
                flush=True,
            )
        finally:
            store.close()


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url())
        run(cluster, sync_check=verify)
        from alembic import command

        from database.manage import configuration

        try:
            command.downgrade(configuration(cluster.target, "app"), "app_0014")
        except ValueError as exc:
            assert "retained" in str(exc)
        else:
            raise AssertionError("populated sync downgrade accepted")
        print("PASS populated sync history downgrade refusal", flush=True)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
