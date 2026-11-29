"""Immutable large CSV parents and fenced child-stage receipts."""

from pathlib import Path

from alembic import op

revision = "wf_0009"
down_revision = "wf_0008"
branch_labels = None
depends_on = None


def upgrade():
    op.get_bind().exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("upgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )


def downgrade():
    raise ValueError("Large-batch evidence must be retained; use forward repair")
