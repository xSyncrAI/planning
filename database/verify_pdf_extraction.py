"""072 zero-provider-call durable extraction recovery on owned PostgreSQL."""

# Keep reviewed SQL intact.
# ruff: noqa: E501
import copy
import json
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from alembic import command
from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate

ROOT = Path(__file__).resolve().parents[1]


def verify(cluster):
    from src.contracts.business_transport import canonical, fingerprint
    from src.contracts.business_v4 import DocumentExtraction, extraction_profile

    data = json.loads(
        (
            ROOT / "agentic-workflow/contracts/candidates/pdf-v4-2/submission.json"
        ).read_text()
    )
    data["request"]["configuration"]["extraction"]["authorized_run_id"] = str(uuid4())
    engine = create_engine(cluster.target.url("workflow"), hide_parameters=True)

    def call(sql, **params):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_workflow")
            return c.scalar(text(sql), params)

    def enqueue(payload, generation=None):
        payload = copy.deepcopy(payload)
        req = payload["request"]
        req["request_id"] = str(uuid4())
        if generation:
            req["extraction_generation"] = str(generation)
        payload["request_fingerprint"] = fingerprint(req)
        call(
            "SELECT workflow.enqueue(:id,:request,:org,:case,CAST(:payload AS jsonb),:hash,:schema,:pack,:version)",
            id=uuid4(),
            request=req["request_id"],
            org=req["organization_id"],
            case=req["case_id"],
            payload=canonical(payload),
            hash=fingerprint(payload),
            schema=payload["transport_version"],
            pack="procure_to_pay",
            version="fixture-v0.1",
        )
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_workflow")
            return dict(
                c.execute(
                    text("SELECT * FROM workflow.claim_pdf(:token)"),
                    dict(token=uuid4()),
                )
                .mappings()
                .one()
            )

    def fenced(fn, job, suffix="", **params):
        return call(
            "SELECT workflow." + fn + "(:job,:token,:generation" + suffix + ")",
            job=job["id"],
            token=job["lease_token"],
            generation=job["lease_generation"],
            **params,
        )

    doc = next(d for d in data["documents"] if d["profile"] == "pdf")
    cfg = data["request"]["configuration"]["extraction"]
    profile = fingerprint(extraction_profile(cfg))
    cost = (
        Decimal(cfg["limits"]["input_tokens"]) * Decimal(cfg["input_usd_per_million"])
        + Decimal(cfg["limits"]["output_tokens"])
        * Decimal(cfg["output_usd_per_million"])
    ) / 1000000

    def claim(job):
        return fenced(
            "pdf_claim", job, ",:doc,:profile", doc=doc["document_id"], profile=profile
        )

    def reserve(job, attempt, ordinal=1, amount=cost):
        return fenced(
            "pdf_reserve",
            job,
            ",:attempt,:ordinal,:cost",
            attempt=attempt,
            ordinal=ordinal,
            cost=amount,
        )

    def record(job, attempt, ordinal=1, outcome="timeout", fields=None):
        value = dict(
            ordinal=ordinal,
            outcome=outcome,
            requested_model=cfg["model"],
            returned_model=cfg["model"] if outcome == "completed" else None,
            input_tokens=100 if outcome == "completed" else None,
            output_tokens=100 if outcome == "completed" else None,
            reserved_usd=str(cost),
            timeout_seconds=30.0,
            latency_seconds=0.1,
        )
        assert fenced(
            "pdf_record",
            job,
            ",:attempt,:ordinal,CAST(:record AS jsonb),CAST(:fields AS jsonb)",
            attempt=attempt,
            ordinal=ordinal,
            record=canonical(value),
            fields=canonical(fields) if fields is not None else None,
        )
        return value

    def complete(job, owned, calls, state="transient_failed", fields=None):
        result = dict(
            schema_version="durable-extraction-v1",
            id=str(owned["extraction_id"]),
            organization_id=data["request"]["organization_id"],
            document_id=doc["document_id"],
            occurrence_id=doc["occurrence_id"],
            content_hash=doc["content_hash"],
            preparation_fingerprint=doc["preparation_fingerprint"],
            configuration_fingerprint=profile,
            generation=str(owned["generation"]),
            state=state,
            failure_code=None
            if state == "completed"
            else "extraction_"
            + ("indeterminate" if state == "indeterminate" else "provider_unavailable"),
            fields=fields or [],
            calls=calls,
        )
        DocumentExtraction.model_validate_json(canonical(result))
        assert fenced(
            "pdf_complete",
            job,
            ",:attempt,CAST(:result AS jsonb)",
            attempt=owned["extraction_id"],
            result=canonical(result),
        )
        return result

    try:
        first, second = enqueue(data), enqueue(data)
        with ThreadPoolExecutor(max_workers=2) as pool:
            raced = list(pool.map(claim, [first, second]))
        assert (
            sum("extraction_id" in x for x in raced) == 1
            and sum(x.get("waiting", False) for x in raced) == 1
        )
        owner, waiting = (
            (first, second) if "extraction_id" in raced[0] else (second, first)
        )
        owned = next(x for x in raced if "extraction_id" in x)
        attempt = owned["extraction_id"]
        assert not reserve(owner, attempt, amount=cost / 2)
        assert reserve(owner, attempt)
        assert not reserve(owner, attempt)
        calls = [record(owner, attempt)]
        assert reserve(owner, attempt, 2)
        calls.append(record(owner, attempt, 2))
        assert not reserve(owner, attempt, 3)
        failed = complete(owner, owned, calls)
        assert claim(waiting)["record"] == failed
        # An ordinary durable retry preserves the owner's generation and spends nothing.
        automatic = enqueue(data)
        assert claim(automatic)["record"] == failed
        # Only a new explicit owner command may reopen a known transient terminal outcome.
        explicit = enqueue(data, uuid4())
        retry = claim(explicit)
        assert retry["extraction_id"] != attempt and reserve(
            explicit, retry["extraction_id"]
        )
        fields = [
            dict(
                field_path="header.invoice_number",
                raw="INV-P1-101",
                uncertain=False,
                spans=[dict(region="r1", start=0, end=10)],
            )
        ]
        success = complete(
            explicit,
            retry,
            [
                record(
                    explicit, retry["extraction_id"], outcome="completed", fields=fields
                )
            ],
            "completed",
            fields,
        )
        assert claim(enqueue(data, uuid4()))["record"] == success
        # Cache identity excludes run budgets; a new authorized run reuses success.
        new_run = copy.deepcopy(data)
        new_run["request"]["configuration"]["extraction"]["authorized_run_id"] = str(
            uuid4()
        )
        assert claim(enqueue(new_run, uuid4()))["record"] == success
        for table in ("pdf_batches", "pdf_documents", "pdf_extractions", "pdf_calls"):
            try:
                call("DELETE FROM workflow." + table)
                raise AssertionError("runtime ledger mutation permitted")
            except Exception as exc:
                assert "permission denied" in str(exc)
        with cluster.admin() as c:
            totals = c.execute(
                "SELECT requests,reserved FROM workflow.matching_runs WHERE run_id=%s",
                (cfg["authorized_run_id"],),
            ).fetchone()
            assert totals == (3, cost * 3)
        print(
            "PASS concurrent ownership, explicit transient generations, semantic success reuse, immutable audit and runtime grants",
            flush=True,
        )
        # A different immutable document identity isolates the unknown-dispatch scenario.
        unknown_data = copy.deepcopy(data)
        unknown_doc = next(
            d for d in unknown_data["documents"] if d["profile"] == "pdf"
        )
        unknown_doc["document_id"] = str(uuid4())
        original_doc = doc
        doc = unknown_doc
        crashed = enqueue(unknown_data)
        unresolved = claim(crashed)
        assert reserve(crashed, unresolved["extraction_id"])
        with cluster.admin() as c:
            c.execute(
                "UPDATE workflow.jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE id=%s",
                (crashed["id"],),
            )
        replacement = enqueue(unknown_data, uuid4())
        recovered = claim(replacement)
        assert (
            recovered["phase"] == "indeterminate"
            and recovered["calls"][0]["record"] is None
        )
        assert not reserve(replacement, recovered["extraction_id"], 2)
        unknown_call = dict(
            ordinal=1,
            outcome="indeterminate",
            requested_model=cfg["model"],
            returned_model=None,
            input_tokens=None,
            output_tokens=None,
            reserved_usd=str(cost),
            timeout_seconds=None,
            latency_seconds=None,
        )
        uncertain = complete(replacement, recovered, [unknown_call], "indeterminate")
        assert claim(enqueue(unknown_data, uuid4()))["record"] == uncertain
        assert not reserve(crashed, unresolved["extraction_id"], 2)
        doc = original_doc
        with cluster.admin() as c:
            assert c.execute(
                "SELECT requests,reserved FROM workflow.matching_runs WHERE run_id=%s",
                (cfg["authorized_run_id"],),
            ).fetchone() == (4, cost * 4)
        print(
            "PASS crash-after-reservation stays charged, lease fencing and indeterminate non-redispatch across owner commands",
            flush=True,
        )
        # Two different documents race for the final shared batch/run slot.
        raced_data = copy.deepcopy(data)
        raced_cfg = raced_data["request"]["configuration"]["extraction"]
        raced_cfg.update(authorized_run_id=str(uuid4()), run_requests=1)
        raced_cfg["limits"]["batch_requests"] = 1
        first_racer = enqueue(raced_data, uuid4())
        first_attempt = claim(first_racer)
        second_data = json.loads(
            canonical(raced_data).replace(doc["document_id"], str(uuid4()))
        )
        second_doc = next(d for d in second_data["documents"] if d["profile"] == "pdf")
        second_racer = enqueue(second_data, uuid4())
        second_attempt = fenced(
            "pdf_claim",
            second_racer,
            ",:doc,:profile",
            doc=second_doc["document_id"],
            profile=profile,
        )
        with ThreadPoolExecutor(max_workers=2) as pool:
            reserved = list(
                pool.map(
                    lambda pair: reserve(*pair),
                    [
                        (first_racer, first_attempt["extraction_id"]),
                        (second_racer, second_attempt["extraction_id"]),
                    ],
                )
            )
        assert sum(reserved) == 1
        winner = (
            (first_racer, first_attempt)
            if reserved[0]
            else (second_racer, second_attempt)
        )
        assert not reserve(winner[0], winner[1]["extraction_id"], 2)
        with cluster.admin() as c:
            assert c.execute(
                "SELECT requests,reserved FROM workflow.matching_runs WHERE run_id=%s",
                (raced_cfg["authorized_run_id"],),
            ).fetchone() == (1, cost)
            assert c.execute(
                "SELECT requests,reserved FROM workflow.pdf_batches WHERE run_id=%s",
                (raced_cfg["authorized_run_id"],),
            ).fetchone() == (1, cost)
        print(
            "PASS concurrent final-slot reservations and no second dispatch while preceding outcome is unknown",
            flush=True,
        )
        try:
            command.downgrade(configuration(cluster.target, "workflow"), "wf_0005")
            raise AssertionError("populated ledger downgrade permitted")
        except ValueError as exc:
            assert "history must be retained" in str(exc)
    finally:
        engine.dispose()


def main():
    cluster = DisposableCluster().start()
    try:
        # Roundtrip the extraction ledger at its own revision, before the
        # forward-only telemetry migration. Current-head runtime checks follow.
        initialize(
            cluster.target, cluster.admin_url(), revisions={"workflow": "wf_0006"}
        )
        command.downgrade(configuration(cluster.target, "workflow"), "wf_0005")
        migrate(cluster.target, "workflow")
        verify(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
