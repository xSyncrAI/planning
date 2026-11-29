"""Real concurrent CSV reservations in an owned database; zero SDK calls."""

# Synthetic protocol records stay readable; diagnostics remain private.
# ruff: noqa: C408, BLE001

import json
import runpy
import sys
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "agentic-workflow"))

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v3 import MatchingConfiguration, MatchingInvestigation
from src.database import DatabaseSettings
from src.durable_store import DurableStore
from src.large_csv_store import CsvStore

from database.cluster import DisposableCluster
from database.manage import initialize


def run(cluster):
    make = runpy.run_path(str(ROOT / "backend/tests/test_large_csv_contracts.py"))[
        "snapshot"
    ]
    payload = make(6)
    cfg = MatchingConfiguration.model_validate_json(
        json.dumps(
            dict(
                mode="openai",
                model="offline-only",
                authorized_run_id=str(uuid4()),
                run_requests=1,
                run_spend_usd="2",
                batch_spend_usd="2",
                input_usd_per_million="1",
                output_usd_per_million="1",
                limits=dict(case_requests=2, batch_requests=1, input_tokens=1000),
            )
        )
    ).model_dump(mode="json")
    payload["configuration"]["matching"] = cfg
    for request in payload["requests"]:
        request["configuration"]["matching"] = cfg
    target = cluster.target
    settings = DatabaseSettings(
        url=target.url("workflow").render_as_string(hide_password=False),
        capability="workflow",
    )
    stores = [DurableStore(settings), DurableStore(settings)]
    queues = [CsvStore(store) for store in stores]
    try:
        parent = queues[0].enqueue(payload)
        jobs = [queue.claim() for queue in queues]
        claims = []
        for queue, job in zip(queues, jobs, strict=True):
            case = job["input_payload"]["case_ids"][0]
            claimed = queue.matching("matching_claim", job, case=case, view="a" * 64)
            claims.append(claimed)
        cost = Decimal("0.002024")
        with ThreadPoolExecutor(2) as pool:
            reserved = list(
                pool.map(
                    lambda index: queues[index].matching(
                        "matching_reserve",
                        jobs[index],
                        investigation=claims[index]["investigation_id"],
                        ordinal=1,
                        cost=cost,
                    ),
                    [0, 1],
                )
            )
        assert sorted(reserved) == [False, True]
        winner = reserved.index(True)
        losing = 1 - winner
        assert not queues[losing].matching(
            "matching_reserve",
            jobs[losing],
            investigation=claims[losing]["investigation_id"],
            ordinal=1,
            cost=cost,
        )
        queues[losing].fail(jobs[losing], "provider_budget_exhausted")
        with cluster.admin() as connection:
            row = connection.execute(
                "SELECT requests,reserved FROM workflow.matching_runs WHERE run_id=%s",
                (cfg["authorized_run_id"],),
            ).fetchone()
            assert row == (1, cost)
            connection.execute(
                "UPDATE workflow.csv_tasks SET lease_expires_at=clock_timestamp()-interval '1 second' WHERE id=%s",
                (jobs[winner]["id"],),
            )
        assert queues[0].claim() is None
        with cluster.admin() as connection:
            connection.execute(
                "UPDATE workflow.csv_tasks SET available_at=clock_timestamp()-interval '1 second' WHERE id=%s",
                (jobs[winner]["id"],),
            )
        recovered = queues[0].claim()
        assert recovered["lease_generation"] == 2
        claimed = queues[0].matching(
            "matching_claim",
            recovered,
            case=recovered["input_payload"]["case_ids"][0],
            view="a" * 64,
        )
        assert claimed["state"] == "indeterminate" and len(claimed["calls"]) == 1
        assert claimed["calls"][0]["record"] is None
        assert not queues[0].matching(
            "matching_reserve",
            recovered,
            investigation=claimed["investigation_id"],
            ordinal=2,
            cost=cost,
        )
        assert not queues[winner].matching(
            "matching_record",
            jobs[winner],
            investigation=claimed["investigation_id"],
            ordinal=1,
            record="{}",
        )
        record = MatchingInvestigation.model_validate_json(
            canonical(
                dict(
                    investigation_id=claimed["investigation_id"],
                    organization_id=payload["organization_id"],
                    batch_id=payload["batch_id"],
                    snapshot_id=payload["snapshot_id"],
                    case_id=recovered["input_payload"]["case_ids"][0],
                    input_revision="1",
                    context_fingerprint=payload["requests"][0]["context_fingerprint"],
                    configuration_fingerprint=fingerprint(cfg),
                    view_fingerprint="a" * 64,
                    provider="openai",
                    state="failed",
                    failure_code="matching_indeterminate",
                    calls=[
                        dict(
                            ordinal=1,
                            requested_model="offline-only",
                            returned_model=None,
                            outcome="indeterminate",
                            input_tokens=None,
                            output_tokens=None,
                            reserved_usd=str(cost),
                            response_json=None,
                        )
                    ],
                )
            )
        )
        assert queues[0].matching(
            "matching_complete",
            recovered,
            investigation=claimed["investigation_id"],
            result=record.model_dump_json(),
        )
        again = queues[0].matching(
            "matching_claim",
            recovered,
            case=recovered["input_payload"]["case_ids"][0],
            view="a" * 64,
        )
        assert again["result"]["investigation_id"] == str(record.investigation_id)
        with cluster.admin() as connection:
            assert connection.execute(
                "SELECT requests,reserved FROM workflow.matching_runs WHERE run_id=%s",
                (cfg["authorized_run_id"],),
            ).fetchone() == (1, cost)
            assert (
                connection.execute(
                    "SELECT count(*) FROM workflow.csv_matching_calls"
                ).fetchone()[0]
                == 1
            )
        assert queues[0].status(payload["organization_id"], parent)
        print(
            "PASS CSV budgets: one concurrent reservation, unchanged run/batch ceilings, retained uncertain spend, lost-lease denial and completed investigation reuse; zero SDK calls"
        )
    finally:
        for store in stores:
            store.close()


def main():
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url())
        run(cluster)
    finally:
        cluster.close()


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        import tempfile
        import traceback

        with tempfile.NamedTemporaryFile(
            mode="w", prefix="csv-budget-failure-", suffix=".log", delete=False
        ) as diagnostic:
            diagnostic.write(traceback.format_exc())
            print(
                "FAIL CSV budgets:",
                type(exc).__name__,
                "private diagnostic:",
                diagnostic.name,
            )
        raise SystemExit(1) from None
