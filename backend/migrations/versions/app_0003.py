"""Restricted owner registration and pre-login browser contexts."""

from pathlib import Path

from alembic import op

revision = "app_0003"
down_revision = "app_0002"
branch_labels = None
depends_on = None


def upgrade():
    op.get_bind().exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("upgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )


def downgrade():
    raise ValueError("Account schema rollback requires a reviewed forward fix")
