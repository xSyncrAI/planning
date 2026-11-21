"""071 durable budgets/lease tests on a harness-owned disposable PostgreSQL."""

# SQL remains intact for review.
# ruff: noqa: E501

import copy
import json
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

from alembic import command
from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate

ROOT = Path(__file__).resolve().parents[1]


def fixture():
    from src.contracts.business_transport import fingerprint
    from src.contracts.business_v3 import MatchingConfiguration

    payload = json.loads(
        (ROOT / "backend/tests/integration/application-envelope.json").read_text()
    )
    cfg = MatchingConfiguration.model_validate_json(
        json.dumps(
            dict(
                mode="openai",
                model="offline-test-model",
                authorized_run_id=str(uuid4()),
                run_requests=6,
                run_spend_usd="0.15",
                batch_spend_usd="0.10",
                input_usd_per_million="1",
                output_usd_per_million="2",
            )
        )
    ).model_dump(mode="json")
    payload.update(
        transport_version="durable-business-v3",
        mapping_version="application-source-v3",
        graph_version="business-pipeline-v2",
    )
    payload["request"]["request_id"] = str(uuid4())
    payload["request"]["configuration"]["matching"] = cfg
    payload["request_fingerprint"] = fingerprint(payload["request"])
    return payload


def verify(cluster):
    from src.contracts.business_transport import canonical, fingerprint

    engine = create_engine(cluster.target.url("workflow"), hide_parameters=True)
    payload = fixture()

    def call(sql, **params):
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_workflow")
            return c.scalar(text(sql), params)

    def enqueue(data):
        req = data["request"]
        return call(
            "SELECT workflow.enqueue(:id,:request,:org,:case,CAST(:payload AS jsonb),:hash,:schema,:pack,:version)",
            id=uuid4(),
            request=req["request_id"],
            org=req["organization_id"],
            case=req["case_id"],
            payload=canonical(data),
            hash=fingerprint(data),
            schema=data["transport_version"],
            pack="procure_to_pay",
            version="fixture-v0.1",
        )

    def claim_job():
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_workflow")
            return dict(
                c.execute(
                    text("SELECT * FROM workflow.claim_matching(:token)"),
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

    try:
        enqueue(payload)
        assert (
            call("SELECT count(*) FROM workflow.claim_business(:token)", token=uuid4())
            == 0
        )
        first = claim_job()
        case = payload["context"]["registry"][0]["case_id"]

        def claim(job, case_id=case):
            return fenced(
                "matching_claim", job, ",:case,:view", case=case_id, view="0" * 64
            )

        owned = claim(first)
        inv = owned["investigation_id"]
        assert owned["state"] == "running" and owned["calls"] == []
        duplicate = copy.deepcopy(payload)
        duplicate["request"]["request_id"] = str(uuid4())
        duplicate["request_fingerprint"] = fingerprint(duplicate["request"])
        enqueue(duplicate)
        second = claim_job()
        assert claim(second) == {"waiting": True}
        cost = Decimal("0.01024")
        assert not fenced(
            "matching_reserve",
            first,
            ",:inv,:ordinal,:cost",
            inv=inv,
            ordinal=1,
            cost=cost / 2,
        )
        for number in range(1, 5):
            assert fenced(
                "matching_reserve",
                first,
                ",:inv,:ordinal,:cost",
                inv=inv,
                ordinal=number,
                cost=cost,
            )
            assert not fenced(
                "matching_reserve",
                first,
                ",:inv,:ordinal,:cost",
                inv=inv,
                ordinal=number,
                cost=cost,
            )
            record = dict(
                ordinal=number,
                requested_model="offline-test-model",
                returned_model=None,
                outcome="timeout",
                input_tokens=None,
                output_tokens=None,
                reserved_usd=str(cost),
                response_json=None,
            )
            assert fenced(
                "matching_record",
                first,
                ",:inv,:ordinal,CAST(:record AS jsonb)",
                inv=inv,
                ordinal=number,
                record=canonical(record),
            )
            assert not fenced(
                "matching_record",
                first,
                ",:inv,:ordinal,CAST(:record AS jsonb)",
                inv=inv,
                ordinal=number,
                record=canonical(record),
            )
        assert not fenced(
            "matching_reserve",
            first,
            ",:inv,:ordinal,:cost",
            inv=inv,
            ordinal=5,
            cost=cost,
        )
        result = dict(
            investigation_id=inv,
            organization_id=payload["request"]["organization_id"],
            case_id=case,
            view_fingerprint="0" * 64,
            configuration_fingerprint=fingerprint(
                payload["request"]["configuration"]["matching"]
            ),
            state="failed",
            failure_code="matching_provider_unavailable",
            calls=[{**record, "ordinal": n} for n in range(1, 5)],
        )
        assert fenced(
            "matching_complete",
            first,
            ",:inv,CAST(:result AS jsonb)",
            inv=inv,
            result=canonical(result),
        )
        assert claim(second)["result"] == result
        assert fenced(
            "matching_complete",
            first,
            ",:inv,CAST(:result AS jsonb)",
            inv=inv,
            result=canonical(result),
        )
        altered = {**result, "failure_code": "changed"}
        assert not fenced(
            "matching_complete",
            first,
            ",:inv,CAST(:result AS jsonb)",
            inv=inv,
            result=canonical(altered),
        )
        # Runtime cannot directly mutate or erase ledgers.
        for table in (
            "matching_runs",
            "matching_batches",
            "matching_calls",
            "matching_investigations",
        ):
            try:
                call("DELETE FROM workflow." + table)
                raise AssertionError("runtime ledger mutation permitted")
            except Exception as exc:
                assert "permission denied" in str(exc)
        with cluster.admin() as c:
            row = c.execute(
                "SELECT requests,reserved FROM workflow.matching_runs"
            ).fetchone()
            assert row[0] == 4 and row[1] == cost * 4
            c.execute(
                "UPDATE workflow.jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE id=%s",
                (first["id"],),
            )
        assert not fenced(
            "matching_reserve",
            first,
            ",:inv,:ordinal,:cost",
            inv=inv,
            ordinal=5,
            cost=cost,
        )
        assert not fenced(
            "matching_complete",
            first,
            ",:inv,CAST(:result AS jsonb)",
            inv=inv,
            result=canonical(result),
        )
        other_case = payload["context"]["registry"][1]["case_id"]
        pending = claim(second, other_case)
        other_inv = pending["investigation_id"]
        for ordinal in (1, 2):
            assert fenced(
                "matching_reserve",
                second,
                ",:inv,:ordinal,:cost",
                inv=other_inv,
                ordinal=ordinal,
                cost=cost,
            )
        assert not fenced(
            "matching_reserve",
            second,
            ",:inv,:ordinal,:cost",
            inv=other_inv,
            ordinal=3,
            cost=cost,
        )
        with cluster.admin() as c:
            c.execute(
                "UPDATE workflow.jobs SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE id=%s",
                (second["id"],),
            )
        retry = copy.deepcopy(payload)
        retry["request"]["request_id"] = str(uuid4())
        retry["request_fingerprint"] = fingerprint(retry["request"])
        enqueue(retry)
        replacement = claim_job()
        recovered = claim(replacement, other_case)
        assert recovered["state"] == "indeterminate"
        assert len(recovered["calls"]) == 2
        assert all(x["record"] is None for x in recovered["calls"])
        assert not fenced(
            "matching_reserve",
            replacement,
            ",:inv,:ordinal,:cost",
            inv=other_inv,
            ordinal=3,
            cost=cost,
        )
        with cluster.admin() as c:
            totals = c.execute(
                "SELECT requests,reserved FROM workflow.matching_runs"
            ).fetchone()
            assert totals[0] == 6 and totals[1] == cost * 6
        from concurrent.futures import ThreadPoolExecutor

        fresh = fixture()
        enqueue(fresh)
        first_racer = claim_job()
        fresh["request"]["request_id"] = str(uuid4())
        fresh["request_fingerprint"] = fingerprint(fresh["request"])
        enqueue(fresh)
        second_racer = claim_job()
        case_id = fresh["context"]["registry"][0]["case_id"]
        with ThreadPoolExecutor(max_workers=2) as pool:
            raced = list(
                pool.map(lambda job: claim(job, case_id), [first_racer, second_racer])
            )
        assert sum("investigation_id" in item for item in raced) == 1
        assert sum(item.get("waiting", False) for item in raced) == 1
        expanded = fixture()
        cfg = expanded["request"]["configuration"]["matching"]
        cfg.update(run_requests=48, run_spend_usd="2.00", batch_spend_usd="1.00")
        cfg["limits"].update(case_requests=8, batch_requests=10, input_tokens=32768)
        expanded["request_fingerprint"] = fingerprint(expanded["request"])
        enqueue(expanded)
        expanded_job = claim_job()
        members = expanded["context"]["registry"]
        assert len(members) >= 2
        first = claim(expanded_job, members[0]["case_id"])["investigation_id"]
        expanded_cost = (Decimal(32768) + Decimal(1024) * 2) / Decimal(1000000)
        for ordinal in range(1, 9):
            assert fenced(
                "matching_reserve",
                expanded_job,
                ",:inv,:ordinal,:cost",
                inv=first,
                ordinal=ordinal,
                cost=expanded_cost,
            )
        assert not fenced(
            "matching_reserve",
            expanded_job,
            ",:inv,:ordinal,:cost",
            inv=first,
            ordinal=9,
            cost=expanded_cost,
        )
        second = claim(expanded_job, members[1]["case_id"])["investigation_id"]
        for ordinal in (1, 2):
            assert fenced(
                "matching_reserve",
                expanded_job,
                ",:inv,:ordinal,:cost",
                inv=second,
                ordinal=ordinal,
                cost=expanded_cost,
            )
        assert not fenced(
            "matching_reserve",
            expanded_job,
            ",:inv,:ordinal,:cost",
            inv=second,
            ordinal=3,
            cost=expanded_cost,
        )
        print(
            "PASS expanded eight-case/ten-batch reservations and no overflow dispatch",
            flush=True,
        )
        print(
            "PASS fenced shared investigations, immutable records, call/cost limits, duplicate jobs and runtime grants",
            flush=True,
        )
    finally:
        engine.dispose()


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url())
        # Empty-ledger downgrade/re-upgrade retains old business/skeleton history.
        command.downgrade(configuration(cluster.target, "workflow"), "wf_0003")
        migrate(cluster.target, "workflow")
        verify(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
