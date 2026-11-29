"""040 decisions over the real owner pipeline on disposable PostgreSQL only."""

# Fixture SQL is kept intact for review.
# ruff: noqa: E501
import csv
import hashlib
import io
import json
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import patch
from uuid import uuid4

from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate
from database.verify_analysis_requests import run
from database.verify_business_pipeline import probe


def decisions(cluster, client, principal, **kwargs):
    from src.decision_models import DecisionReceipt

    client.headers.update(
        {
            "Origin": client.app.state.settings.account_trusted_origins[0],
            "X-CSRF-Token": client.cookies.get("xs_owner_local"),
        }
    )
    case = kwargs["case"]
    org = principal.organization_id
    base = f"/api/v1/organizations/{org}/cases/{case}"
    response = client.get(base + "/decision-context?limit=1")
    assert response.status_code == 200, response.text
    ctx = response.json()
    assert ctx["analysis_freshness"] == "current"
    items = list(ctx["items"])
    while ctx["next_cursor"]:
        response = client.get(
            base + "/decision-context",
            params={"cursor": ctx["next_cursor"], "limit": 1},
        )
        assert response.status_code == 200, response.text
        ctx = response.json()
        items.extend(ctx["items"])
    print(
        "040 current scope checks",
        [(x["check_type"], x["eligible"]) for x in items],
        flush=True,
    )
    semantic_checks(cluster, org, case)
    command = dict(
        kind="request_more",
        expected_case_version=ctx["case_version"],
        idempotency_key=str(uuid4()),
        rationale="Please supply synthetic supporting evidence.",
        authority_basis="Owner synthetic review",
        scopes=[],
        provenance_ids=[],
    )
    if items and not any(i["eligible"] for i in items):
        command["scopes"] = [
            dict(
                issue_id=items[0]["issue_id"], observation_id=items[0]["observation_id"]
            )
        ]
    for headers in ({"Origin": "https://foreign.invalid"}, {"X-CSRF-Token": "invalid"}):
        assert (
            client.post(base + "/decisions", json=command, headers=headers).status_code
            == 403
        )
    assert client.post(
        f"/api/v1/organizations/{uuid4()}/cases/{case}/decisions", json=command
    ).status_code in (403, 404)
    with cluster.admin() as c:
        c.execute(
            "CREATE FUNCTION app.verify_decision_fault() RETURNS trigger LANGUAGE plpgsql AS $$ BEGIN IF NEW.event_type='reviewer_decision' THEN RAISE EXCEPTION 'injected040'; END IF; RETURN NEW; END $$"
        )
        c.execute(
            "CREATE TRIGGER verify_decision_fault BEFORE INSERT ON app.case_events FOR EACH ROW EXECUTE FUNCTION app.verify_decision_fault()"
        )
    try:
        assert client.post(base + "/decisions", json=command).status_code == 503
        with cluster.admin() as c:
            assert c.execute(
                "SELECT version FROM app.cases WHERE id=%s", (case,)
            ).fetchone()[0] == int(ctx["case_version"])
            assert (
                c.execute(
                    "SELECT count(*) FROM app.case_decisions WHERE organization_id=%s AND case_id=%s AND idempotency_key=%s",
                    (org, case, command["idempotency_key"]),
                ).fetchone()[0]
                == 0
            )
    finally:
        with cluster.admin() as c:
            c.execute("DROP TRIGGER verify_decision_fault ON app.case_events")
            c.execute("DROP FUNCTION app.verify_decision_fault()")
    receipt = client.post(base + "/decisions", json=command)
    assert receipt.status_code == 200, receipt.text
    receipt = receipt.json()
    DecisionReceipt.model_validate_json(json.dumps(receipt))
    assert client.post(base + "/decisions", json=command).json() == receipt
    changed = command | {"rationale": "Different synthetic justification."}
    assert (
        client.post(base + "/decisions", json=changed).json()["error"]["code"]
        == "idempotency_conflict"
    )
    assert (
        client.post(
            base + "/decisions", json=command | {"idempotency_key": str(uuid4())}
        ).json()["error"]["code"]
        == "version_conflict"
    )
    assert client.get(base + "/decisions/" + receipt["decision_id"]).json() == receipt
    assert client.get(base + "/decisions?limit=1").json()["items"] == [receipt]
    detail = client.get(base).json()
    assert detail["status"] == "awaiting_information"
    current = receipt["resulting_case_version"]
    commands = [
        command | dict(idempotency_key=str(uuid4()), expected_case_version=current)
        for _ in range(2)
    ]
    with ThreadPoolExecutor(2) as pool:
        raced = list(
            pool.map(lambda cmd: client.post(base + "/decisions", json=cmd), commands)
        )
    assert sorted(r.status_code for r in raced) == [200, 409], [r.text for r in raced]
    current = next(
        r.json()["resulting_case_version"] for r in raced if r.status_code == 200
    )
    from fastapi.testclient import TestClient
    from src.apis import create_app

    with TestClient(create_app(client.app.state.settings)) as restarted:
        restarted.cookies.set("xs_owner_local", client.cookies.get("xs_owner_local"))
        assert (
            restarted.get(base + "/decisions/" + receipt["decision_id"]).json()
            == receipt
        )
    eligible = [
        dict(issue_id=x["issue_id"], observation_id=x["observation_id"])
        for x in items
        if x["eligible"]
    ]
    if eligible:
        pricing = next(x for x in items if x["check_type"] == "unit_price_vs_po")
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT category FROM app.issues WHERE id=%s",
                    (pricing["issue_id"],),
                ).fetchone()[0]
                == "input"
            )
        checks = client.get(base + "/checks").json()["items"]
        assert (
            next(x for x in checks if x["check_type"] == "unit_price_vs_po")[
                "issue_category"
            ]
            == "business"
        )
    invalid = [
        dict(issue_id=x["issue_id"], observation_id=x["observation_id"])
        for x in items
        if not x["eligible"]
    ]
    invalid.append(dict(issue_id=str(uuid4()), observation_id=str(uuid4())))
    if invalid:
        r = client.post(
            base + "/decisions",
            json=command
            | dict(
                kind="resolve",
                idempotency_key=str(uuid4()),
                expected_case_version=current,
                scopes=invalid[:1] + eligible[:1],
            ),
        )
        assert r.status_code == 409, r.text
        assert client.get(base).json()["version"] == current
    if eligible:
        with cluster.admin() as c:
            proof = c.execute(
                "SELECT p.id FROM app.issue_observations o JOIN app.check_results ck ON ck.id=o.check_result_id JOIN app.field_provenance p ON p.organization_id=o.organization_id AND (p.check_result_id=ck.id OR p.shared_check_id=ck.canonical_check_id) WHERE o.id=%s AND p.document_id IS NOT NULL ORDER BY p.id LIMIT 1",
                (eligible[0]["observation_id"],),
            ).fetchone()
            unrelated = c.execute(
                "SELECT p.id FROM app.field_provenance p JOIN app.check_results ck ON ck.id=p.check_result_id JOIN app.issue_observations o ON o.check_result_id=ck.id WHERE o.case_id=%s AND o.id<>%s AND ck.result_id=(SELECT accepted_result_id FROM app.cases WHERE id=%s) AND p.document_id IS NOT NULL ORDER BY p.id LIMIT 1",
                (case, eligible[0]["observation_id"], case),
            ).fetchone()
        assert proof
        if unrelated:
            refused = client.post(
                base + "/decisions",
                json=command
                | dict(
                    kind="resolve",
                    idempotency_key=str(uuid4()),
                    expected_case_version=current,
                    scopes=eligible[:1],
                    provenance_ids=[str(unrelated[0])],
                ),
            )
            assert (
                refused.status_code == 409
                and refused.json()["error"]["code"] == "invalid_decision_scope"
            ), refused.text
        r = client.post(
            base + "/decisions",
            json=command
            | dict(
                kind="resolve",
                idempotency_key=str(uuid4()),
                expected_case_version=current,
                scopes=eligible[:1],
                provenance_ids=[str(proof[0])],
            ),
        )
        assert r.status_code == 200, r.text
        print("040 scoped resolution", r.json()["committed_state"], flush=True)
        current = r.json()["resulting_case_version"]
        assert r.json()["committed_state"]["current_outcome"] == "awaiting_review"
        if len(eligible) > 1:
            r = client.post(
                base + "/decisions",
                json=command
                | dict(
                    kind="resolve",
                    idempotency_key=str(uuid4()),
                    expected_case_version=current,
                    scopes=eligible[1:],
                ),
            )
            assert r.status_code == 200, r.text
            assert r.json()["committed_state"]["current_outcome"] == "human_resolved", (
                r.text
            )
            from database.verify_summary import connected_summary

            connected_summary(client, org, kwargs["batch"])
            rerun(cluster, client, principal, **kwargs)
            detail = client.get(base).json()
            assert detail["status"] == "human_resolved", detail["state"]
            current = detail["version"]

            def correct_during_run():
                line = client.get(base).json()["lines"]["items"][0]["line_id"]
                sources = client.get(
                    base + "/correction-sources",
                    params={"field": "unit_price", "line_id": line},
                )
                assert sources.status_code == 200 and sources.json()["items"], (
                    sources.text
                )
                version = client.get(base).json()["version"]
                correction = dict(
                    expected_case_version=version,
                    idempotency_key="changed-price040",
                    rationale="Synthetic corrected price for scope renewal.",
                    fields=[
                        dict(
                            line_id=line,
                            field="unit_price",
                            replacement_raw="22.00",
                            citation_ids=[sources.json()["items"][0]["id"]],
                        )
                    ],
                    links=[],
                )
                saved = client.post(base + "/corrections", json=correction)
                assert saved.status_code == 200 and saved.json()["changed"], saved.text

            rerun(
                cluster,
                client,
                principal,
                expected="historical",
                before_dispatch=correct_during_run,
                **kwargs,
            )
            assert client.get(base).json()["state"]["analysis_freshness"] == "stale"
            rerun(cluster, client, principal, **kwargs)
            detail = client.get(base).json()
            assert detail["status"] == "awaiting_review", detail["state"]
            renewed = client.get(base + "/decision-context").json()
            assert any(
                i["check_type"] == "unit_price_vs_po"
                and i["eligible"]
                and not i["resolved"]
                for i in renewed["items"]
            )
            current = detail["version"]
    with cluster.admin() as c:
        c.execute(
            "UPDATE app.cases SET accepted_is_stale=true,version=version+1 WHERE id=%s",
            (case,),
        )
    current = str(int(current) + 1)
    stale = client.post(
        base + "/decisions",
        json=command
        | dict(
            kind="resolve",
            scopes=eligible
            or [dict(issue_id=str(uuid4()), observation_id=str(uuid4()))],
            expected_case_version=current,
            idempotency_key=str(uuid4()),
        ),
    )
    assert (
        stale.status_code == 409 and stale.json()["error"]["code"] == "stale_analysis"
    ), stale.text
    more = client.post(
        base + "/decisions",
        json=command
        | dict(expected_case_version=current, idempotency_key=str(uuid4())),
    )
    assert more.status_code == 200, more.text
    assert more.json()["committed_state"]["analysis_freshness"] == "stale"
    reject = command | dict(kind="reject", scopes=[], idempotency_key=str(uuid4()))
    responses = []

    def reject_during_run():
        reject["expected_case_version"] = client.get(base).json()["version"]
        with ThreadPoolExecutor(2) as pool:
            responses.extend(
                pool.map(
                    lambda _: client.post(base + "/decisions", json=reject), range(2)
                )
            )

    rerun(
        cluster,
        client,
        principal,
        expected="historical",
        before_dispatch=reject_during_run,
        **kwargs,
    )
    assert all(r.status_code == 200 for r in responses), [r.text for r in responses]
    assert responses[0].json() == responses[1].json()
    assert client.post(base + "/decisions", json=command).json() == receipt
    assert client.get(base).json()["status"] == "rejected"
    fresh = reject | dict(
        expected_case_version=responses[0].json()["resulting_case_version"],
        idempotency_key=str(uuid4()),
    )
    assert (
        client.post(base + "/decisions", json=fresh).json()["error"]["code"]
        == "case_not_editable"
    )
    with cluster.admin() as c:
        assert (
            c.execute(
                "SELECT count(*) FROM app.case_events WHERE decision_id=%s",
                (responses[0].json()["decision_id"],),
            ).fetchone()[0]
            == 1
        )
        for role in ("reviewer", "viewer"):
            c.execute(
                "UPDATE app.memberships SET role=%s WHERE organization_id=%s AND user_id=%s",
                (role, org, principal.user_id),
            )
            assert client.get(base + "/decision-context").status_code == 403
            assert client.post(base + "/decisions", json=reject).status_code == 403
        c.execute(
            "UPDATE app.memberships SET role='owner' WHERE organization_id=%s AND user_id=%s",
            (org, principal.user_id),
        )
        c.execute(
            "UPDATE app.memberships SET revoked_at=now() WHERE organization_id=%s AND user_id=%s",
            (org, principal.user_id),
        )
        assert (
            client.get(base + "/decisions/" + receipt["decision_id"]).status_code == 403
        )
        c.execute(
            "UPDATE app.memberships SET revoked_at=NULL WHERE organization_id=%s AND user_id=%s",
            (org, principal.user_id),
        )
    print(
        "PASS 040 real accepted-analysis context, paging, request-more, scope validation, stale resolve, rejection, exact/concurrent retries, history, CSRF and role/tenant gates",
        flush=True,
    )


def connected(cluster, client, principal, fixture, source_bytes):
    # The original 050 race harness replaces accepted results with explicit
    # synthetic race fixtures. Exercise decisions before that substitution.
    from src import case_decisions
    from src.decision_models import DecisionReceipt

    original = case_decisions.apply

    def observed(*args):
        try:
            value = original(*args)
            DecisionReceipt.model_validate_json(json.dumps(value))
            return value
        except Exception as exc:
            from src.authorization import AccessDenied

            if isinstance(exc, AccessDenied):
                raise
            cause = getattr(exc, "orig", exc)
            print("040 publication diagnostic", str(cause), flush=True)
            raise

    def reject_peer(peer, survivor):
        org = principal.organization_id
        headers = {
            "Origin": client.app.state.settings.account_trusted_origins[0],
            "X-CSRF-Token": client.cookies.get("xs_owner_local"),
        }
        with cluster.admin() as c:
            line, row = c.execute(
                "SELECT id,source_row_id FROM app.case_lines WHERE case_id=%s ORDER BY id LIMIT 1",
                (survivor,),
            ).fetchone()
            c.execute(
                "INSERT INTO app.issues(id,organization_id,case_id,line_id,check_type,subject_key,category) VALUES(%s,%s,%s,%s,'unit_price_vs_po',%s,'input')",
                (uuid4(), org, survivor, line, str(survivor) + ":records." + str(row)),
            )
        base = f"/api/v1/organizations/{org}/cases/"
        before = client.get(base + str(survivor)).json()
        version = client.get(base + str(peer)).json()["version"]
        command = dict(
            kind="reject",
            expected_case_version=version,
            idempotency_key="reject040",
            rationale="Synthetic duplicate rejection",
            authority_basis="owner review",
            scopes=[],
            provenance_ids=[],
        )
        r = client.post(base + str(peer) + "/decisions", json=command, headers=headers)
        assert r.status_code == 200, r.text
        after = client.get(base + str(survivor)).json()
        assert int(after["version"]) == int(before["version"]) + 1
        assert after["state"]["current_outcome"] == "pending"
        assert client.get(base + str(peer)).json()["status"] == "rejected"
        return r.json()["decision_id"]

    with (
        patch("src.case_decisions.apply", observed),
        patch("database.verify_business_pipeline.promotion_races", decisions),
    ):
        probe(
            cluster,
            client,
            principal,
            lambda count: business_fixture(cluster, principal, count, source_bytes),
            source_bytes,
            reject_peer=reject_peer,
        )
        probe(
            cluster, client, principal, fixture, source_bytes, reject_peer=reject_peer
        )


def rerun(
    cluster, client, principal, *, expected="accepted", before_dispatch=None, **kwargs
):
    import asyncio
    import time

    import httpx
    from src.sync_store import SyncStore
    from src.sync_worker import SyncWorker

    kwargs["publish"](kwargs["batch"], kwargs["case"], "rerun040-" + str(uuid4()))
    with cluster.admin() as c:
        request = c.execute(
            "SELECT active_request_id FROM app.cases WHERE id=%s", (kwargs["case"],)
        ).fetchone()[0]
    if before_dispatch:
        before_dispatch()
    store = SyncStore(str(kwargs["profile"]))
    ownership_errors = []
    original_owned = store.owned

    def tracked_owned(function, job, **params):
        try:
            value = original_owned(function, job, **params)
            if function == "sync_renew" and not value:
                ownership_errors.append((function, "ownership_lost"))
            return value
        except Exception as exc:
            origin = getattr(exc, "orig", exc)
            ownership_errors.append((function, type(origin).__name__))
            raise

    store.owned = tracked_owned

    async def execute():
        async with httpx.AsyncClient(
            base_url=kwargs["url"],
            headers={"Authorization": "Bearer " + "d" * 64},
            trust_env=False,
            timeout=20,
        ) as http:
            worker = SyncWorker(store, http, str(kwargs["root"]), heartbeat_seconds=0.2)
            task = asyncio.create_task(worker.run())
            try:
                # A canceled/lost renewal fences the attempt until its 60-second
                # lease expires. Allow recovery plus polling/import, not merely
                # the lease duration itself; terminal disposition stays exact.
                deadline = time.monotonic() + 120
                while time.monotonic() < deadline:
                    with cluster.admin() as c:
                        row = c.execute(
                            "SELECT state,last_error FROM app.business_promotions WHERE request_id=%s",
                            (request,),
                        ).fetchone()
                    if row and row[0] in ("accepted", "historical", "invalid"):
                        assert row[0] == expected, row
                        if ownership_errors:
                            print(
                                "040 rerun ownership observations",
                                ownership_errors,
                                flush=True,
                            )
                        return
                    await asyncio.sleep(0.2)
                with cluster.admin() as c:
                    sync = c.execute(
                        "SELECT state,disposition,action,last_error,generation,round(extract(epoch from (lease_expires_at-clock_timestamp()))),round(extract(epoch from (next_attempt_at-clock_timestamp()))) FROM app.sync_jobs WHERE request_id=%s",
                        (request,),
                    ).fetchone()
                    workflow = c.execute(
                        "SELECT state FROM workflow.jobs WHERE id=(SELECT workflow_job_id FROM app.sync_jobs WHERE request_id=%s)",
                        (request,),
                    ).fetchone()
                print(
                    "040 rerun timeout states",
                    {
                        "sync": sync,
                        "workflow": workflow,
                        "promotion": row[0] if row else None,
                        "ownership_errors": ownership_errors,
                    },
                    flush=True,
                )
                raise AssertionError("040 unchanged rerun did not promote")
            finally:
                worker.stopping.set()
                await asyncio.wait_for(task, 10)

    try:
        asyncio.run(execute())
    finally:
        store.close()
    if expected == "accepted":
        with cluster.admin() as c:
            outcome, event = c.execute(
                "SELECT c.last_accepted_outcome,e.metadata->>'outcome' FROM app.cases c JOIN app.case_events e ON e.case_id=c.id AND e.request_id=c.active_request_id AND e.event_type='analysis_accepted' WHERE c.id=%s",
                (kwargs["case"],),
            ).fetchone()
            assert outcome == event, (outcome, event)
    print("PASS 040 real workflow rerun disposition " + expected, flush=True)


def business_fixture(cluster, p, count, source_bytes, shape=None):
    from src import intake
    from src.structured_evidence import SCHEMAS, records

    engine = create_engine(cluster.target.url("app"), hide_parameters=True)

    def call(fn):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                ),
                dict(org=str(p.organization_id), uid=str(p.user_id)),
            )
            return fn(c)

    batch = call(lambda c: intake.create(c, p, "Synthetic decision checks"))["id"]
    attempt = call(lambda c: intake.reserve(c, p, batch, "040-evidence"))
    invoice = dict(
        source_invoice_record_id="record-1",
        invoice_number="INV-040",
        supplier_id="SUP-1",
        supplier_name="Synthetic",
        remit_to_address="Synthetic street",
        po_number="PO-1",
        invoice_date="2026-11-24",
        currency="USD",
        tax="0.00",
        shipping="0.00",
        discount="0.00",
        invoice_total="42.00",
        line_number="1",
        po_line_number="1",
        item_code="ITEM-1",
        quantity="2",
        unit="EA",
        unit_price="21.00",
        line_amount="42.00",
    )
    rows = {
        "invoice": [
            invoice | dict(source_invoice_record_id=f"record-{i + 1}")
            for i in range(count)
        ],
        "supplier": [
            dict(
                supplier_id="SUP-1",
                supplier_name="Synthetic",
                email_domain="example.test",
                remit_to_address="Synthetic street",
            )
        ],
        "po": [
            dict(
                po_number="PO-1",
                supplier_id="SUP-1",
                po_date="2026-11-20",
                currency="USD",
                po_line_number="1",
                item_code="ITEM-1",
                description="Synthetic item",
                ordered_quantity="10",
                unit="EA",
                unit_price="20.00",
            )
        ],
        "receipt": [
            dict(
                receipt_id="R-1",
                receipt_line_id="1",
                receipt_date="2026-11-23",
                supplier_id="SUP-1",
                po_number="PO-1",
                po_line_number="1",
                item_code="ITEM-1",
                received_quantity="1",
                unit="EA",
            )
        ],
    }
    if shape is not None:
        # Other harnesses supply their own synthetic rows for the same pipeline.
        rows = shape(count)
    docs = []
    contents = {}
    try:
        for kind, values in rows.items():
            out = io.StringIO()
            writer = csv.DictWriter(out, fieldnames=SCHEMAS[kind])
            writer.writeheader()
            writer.writerows(values)
            data = out.getvalue().encode()
            digest = hashlib.sha256(data).hexdigest()
            did = uuid4()
            source_bytes[digest] = data
            contents[str(did)] = data
            docs.append(
                dict(
                    id=str(did),
                    filename=kind + ".csv",
                    media_type="text/csv",
                    byte_count=len(data),
                    content_hash=digest,
                )
            )
        call(lambda c: intake.admit(c, p, attempt, docs, uuid4()))
        with cluster.admin() as c:
            for doc in docs:
                c.execute(
                    "UPDATE app.documents SET state='validated' WHERE id=%s",
                    (doc["id"],),
                )
                c.execute(
                    "INSERT INTO app.document_validations(document_id,organization_id,state,detected_profile,validated_hash) VALUES(%s,%s,'succeeded','csv',%s)",
                    (doc["id"], p.organization_id, doc["content_hash"]),
                )
        for _ in docs:
            claim = call(lambda c: c.scalar(text("SELECT app.claim_normalization()")))
            assert claim and claim["document_id"] in contents

            def normalize(c, claim=claim):
                c.exec_driver_sql(
                    "CREATE TEMP TABLE normalization_output(ordinal integer,payload jsonb) ON COMMIT DROP"
                )
                c.exec_driver_sql(
                    "GRANT SELECT ON pg_temp.normalization_output TO xs_gate"
                )
                for i, row in enumerate(records(contents[claim["document_id"]], "csv")):
                    c.execute(
                        text(
                            "INSERT INTO pg_temp.normalization_output VALUES(:i,CAST(:p AS jsonb))"
                        ),
                        dict(i=i, p=json.dumps(row)),
                    )
                return c.scalar(
                    text("SELECT app.publish_normalization(:org,:doc,:token)"),
                    dict(
                        org=p.organization_id,
                        doc=claim["document_id"],
                        token=claim["claim_token"],
                    ),
                )

            assert call(normalize)
        assert "receipt" in call(
            lambda c: intake.finalize(
                c, p, batch, "final040", [d["id"] for d in docs], [], uuid4()
            )
        )
        return batch, docs[0]["id"]
    finally:
        engine.dispose()


def main():
    from alembic import command

    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0027"})
        migration_checks(cluster)
        run(cluster, sync_check=connected)
        try:
            command.downgrade(configuration(cluster.target, "app"), "app_0027")
        except ValueError as exc:
            assert "history must be retained" in str(exc)
        else:
            raise AssertionError("populated decision history downgrade accepted")
    finally:
        cluster.close()


def migration_checks(cluster):
    from alembic import command

    from database.verify_cases import fixtures
    from database.verify_validation import seed

    org, doc = seed(cluster)
    cases, _, _ = fixtures(cluster, org, doc, 1)
    migrate(cluster.target, "app")
    command.downgrade(configuration(cluster.target, "app"), "app_0027")
    migrate(cluster.target, "app")
    migrate(cluster.target, "app")
    with cluster.admin() as c:
        assert (
            c.execute(
                "SELECT count(*) FROM app.cases WHERE id=%s", (cases[0]["case"],)
            ).fetchone()[0]
            == 1
        )
        for table in (
            "case_decisions",
            "decision_scopes",
            "decision_evidence",
            "decision_receipts",
            "decision_resolution_bases",
            "decision_request_targets",
        ):
            assert not c.execute(
                "SELECT has_table_privilege('xs_app',%s,'INSERT')", ("app." + table,)
            ).fetchone()[0]
        for role in ("xs_auth", "xs_client", "xs_sync", "xs_workflow"):
            assert not c.execute(
                "SELECT has_function_privilege(%s,'app.publish_owner_decision(uuid,uuid,jsonb,text)','EXECUTE')",
                (role,),
            ).fetchone()[0]
    print(
        "PASS 040 populated prior-head preservation, empty downgrade/re-upgrade, catalog parity and runtime privilege boundaries",
        flush=True,
    )


def semantic_checks(cluster, org, case):
    from copy import deepcopy

    from src.decision_policy import semantic_basis

    def canonical(value):
        if isinstance(value, list):
            return sorted(
                [canonical(v) for v in value],
                key=lambda v: json.dumps(v, sort_keys=True),
            )
        return (
            {k: canonical(v) for k, v in value.items()}
            if isinstance(value, dict)
            else value
        )

    with cluster.admin() as c:
        payload, env = c.execute(
            "SELECT a.payload,e.payload FROM app.cases c JOIN app.analysis_results a ON a.id=c.accepted_result_id JOIN app.sync_envelopes e ON e.request_id=a.request_id WHERE c.id=%s",
            (case,),
        ).fetchone()
        check = next(v for v in payload["checks"] if v["provenance_ids"])

        def basis(check=check, payload=payload, env=env):
            return c.execute(
                "SELECT app.decision_basis(%s::jsonb,%s::jsonb,%s::jsonb)",
                tuple(json.dumps(v) for v in (check, payload, env)),
            ).fetchone()[0]

        original = basis()
        assert canonical(original) == canonical(semantic_basis(check, payload, env))
        changed = deepcopy(payload)
        ids = {v["id"]: str(uuid4()) for v in changed["provenance"]}
        for node in changed["provenance"]:
            node["id"] = ids[node["id"]]
            node["parents"] = [ids[k] for k in node["parents"]]
        alternate = check | dict(
            id=str(uuid4()), provenance_ids=[ids[k] for k in check["provenance_ids"]]
        )
        assert basis(alternate, changed) == original
        assert basis(check | dict(compared={"changed": "1"})) != original
        changedenv = deepcopy(env)
        changedenv["request"]["configuration"]["definition_fingerprint"] = "f" * 64
        assert basis(env=changedenv) != original
        assert basis(check | dict(provenance_ids=["missing"])) is None
    print(
        "PASS 040 SQL/Python semantic evidence parity, run/node identity independence and material/rule/missing-lineage fences",
        flush=True,
    )


if __name__ == "__main__":
    main()
