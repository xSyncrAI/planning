"""Additive CSV capacity and immutable shared parent retention."""

from pathlib import Path

from alembic import op

revision = "app_0032"
down_revision = "app_0031"
branch_labels = None
depends_on = None


def upgrade():
    op.get_bind().exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("upgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )


def downgrade():
    raise ValueError(
        "CSV analysis history must be retained; disable new admission instead"
    )
