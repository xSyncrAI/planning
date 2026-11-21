"""Frozen live matching configuration."""

from pathlib import Path

from alembic import op

revision = "app_0020"
down_revision = "app_0019"
branch_labels = None
depends_on = None


def upgrade():
    op.get_bind().exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("upgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )


def downgrade():
    c = op.get_bind()
    token = op.get_context().config.attributes.get("disposable_token")
    marker = c.exec_driver_sql(
        "SELECT shobj_description(oid,'pg_database') FROM pg_database "
        "WHERE datname=current_database()"
    ).scalar()
    if not token or marker != "xsyncrai-disposable:" + token:
        raise ValueError("Live matching downgrade requires a harness-owned target")
    if c.exec_driver_sql(
        "SELECT EXISTS(SELECT 1 FROM app.analysis_requests "
        "WHERE input_payload->'configuration' ? 'matching')"
    ).scalar():
        raise ValueError(
            "Live matching request history must be retained; use forward repair"
        )
    c.exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("downgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )
