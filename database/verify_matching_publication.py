"""071 publication pins server selection before dispatch; no provider calls."""

# SQL remains intact for review.
# ruff: noqa: E501

import json
from uuid import uuid4

from sqlalchemy import create_engine, text

from database.cluster import DisposableCluster
from database.manage import initialize
from database.verify_analysis_requests import run


def probe(cluster, client, principal, fixture, source_bytes):
    from src.analysis_models import Command
    from src.analysis_requests import submit
    from src.authorization import AccessDenied
    from src.config import Settings
    from src.contracts.business_v3 import MatchingConfiguration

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
    )
    selected = Settings(_env_file=None, matching_configuration=cfg)
    engine = create_engine(cluster.target.url("app"), hide_parameters=True)

    def start(batch, key, settings):
        ready = client.get(
            f"/api/v1/organizations/{principal.organization_id}/batches/{batch}/analysis-readiness"
        ).json()
        command = Command.model_validate_json(
            json.dumps(
                dict(
                    ready["configuration"],
                    expected_context_generation=ready["expected_context_generation"],
                )
            )
        )
        with engine.begin() as c:
            c.exec_driver_sql("SET LOCAL ROLE xs_app")
            c.execute(
                text(
                    "SELECT set_config('xsyncrai.organization_id',:org,true),set_config('xsyncrai.user_id',:uid,true)"
                ),
                dict(org=str(principal.organization_id), uid=str(principal.user_id)),
            )
            return submit(c, principal, batch, None, key, command, settings)

    try:
        batch, _ = fixture(2)
        receipt = start(batch, "live071", selected)
        with cluster.admin() as c:
            original = c.execute(
                "SELECT input_payload::text,input_fingerprint FROM app.analysis_requests WHERE batch_id=%s ORDER BY id",
                (batch,),
            ).fetchall()
            assert len(original) == 2
            assert all(
                json.loads(row[0])["configuration"]["matching"]
                == cfg.model_dump(mode="json")
                for row in original
            )
        assert start(batch, "live071", Settings(_env_file=None)) == receipt
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT input_payload::text,input_fingerprint FROM app.analysis_requests WHERE batch_id=%s ORDER BY id",
                    (batch,),
                ).fetchall()
                == original
            )
        records = client.get(receipt["requests_url"])
        assert records.status_code == 200
        assert all(
            item["matching_mode"] == "openai"
            and "matching" not in item["configuration"]
            for item in records.json()["items"]
        )
        large, _ = fixture(4)
        try:
            start(large, "too-large071", selected)
            raise AssertionError("oversized live publication succeeded")
        except AccessDenied as exc:
            assert exc.code == "analysis_capacity_exceeded"
        with cluster.admin() as c:
            assert (
                c.execute(
                    "SELECT count(*) FROM app.analysis_requests WHERE batch_id=%s",
                    (large,),
                ).fetchone()[0]
                == 0
            )
            assert (
                c.execute(
                    "SELECT count(*) FROM app.cases WHERE batch_id=%s", (large,)
                ).fetchone()[0]
                == 0
            )
        print(
            "PASS immutable live publication, deterministic retry reuse, safe metadata and pre-publication three-case cap",
            flush=True,
        )
    finally:
        engine.dispose()


def main():
    cluster = DisposableCluster().start()
    try:
        initialize(cluster.target, cluster.admin_url())
        run(cluster, sync_check=probe)
    finally:
        cluster.close()


if __name__ == "__main__":
    main()
