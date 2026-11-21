"""Zero-provider-call replay of the real 071 expanded projection and SQL ceiling."""

import json
from pathlib import Path

from alembic import command

from database.cluster import DisposableCluster
from database.manage import configuration, initialize, migrate


def run():
    root = (
        Path(__file__).resolve().parents[1]
        / "tasks/evidence/xSyncrAI-071/live/expanded-2usd"
    )
    payload = json.loads((root / "offline-replayed-result.json").read_text())
    envelope = json.loads((root / "frozen-replay-envelope.json").read_text())
    cluster = DisposableCluster()
    try:
        cluster.start()
        initialize(cluster.target, cluster.admin_url(), revisions={"app": "app_0019"})

        def accepted(value=payload, env=envelope):
            with cluster.admin() as c:
                return c.execute(
                    "SELECT app.business_complete(%s::jsonb,%s::jsonb)",
                    (json.dumps(value), json.dumps(env)),
                ).fetchone()[0]

        assert not accepted()
        migrate(cluster.target, "app")
        assert accepted()
        excessive = dict(payload, provider_attempts=25)
        assert not accepted(excessive)
        command.downgrade(configuration(cluster.target, "app"), "app_0019")
        assert not accepted()
        migrate(cluster.target, "app")
        assert accepted()
        result = {
            "mode": "offline-zero-provider-calls",
            "historical_dispatches": 14,
            "app_0019_accepts": False,
            "app_0020_accepts": True,
            "twenty_fifth_dispatch_rejected": True,
            "empty_disposable_rollback_reupgrade": True,
        }
        (root / "application-boundary-replay.json").write_text(
            json.dumps(result, indent=2) + "\n"
        )
        print(
            "PASS app_0020: recorded 14-dispatch projection, overflow rejection, "
            "rollback/re-upgrade; zero provider calls"
        )
    finally:
        cluster.close()


if __name__ == "__main__":
    run()
