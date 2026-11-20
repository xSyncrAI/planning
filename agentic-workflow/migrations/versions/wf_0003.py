"""Typed integrated business jobs and capability heartbeat."""

from pathlib import Path

from alembic import context, op
from sqlalchemy import text

revision = "wf_0003"
down_revision = "wf_0002"
branch_labels = None
depends_on = None


def upgrade():
    op.get_bind().exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("upgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )


def downgrade():
    token = context.config.attributes.get("disposable_token")
    marker = op.get_bind().scalar(
        text(
            "SELECT shobj_description(oid,'pg_database') FROM pg_database "
            "WHERE datname=current_database()"
        )
    )
    if not token or marker != "xsyncrai-disposable:" + token:
        raise ValueError("Workflow downgrade requires verified disposable target")
    if op.get_bind().scalar(
        text("SELECT EXISTS(SELECT 1 FROM workflow.jobs WHERE job_kind='business')")
    ):
        raise ValueError("Business history must be retained; use forward repair")
    op.get_bind().exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("downgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )
