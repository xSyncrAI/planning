"""Owner-bound invitation creation; no client exchange/session activation."""

from pathlib import Path

from alembic import op

revision = "app_0016"
down_revision = "app_0015"
branch_labels = None
depends_on = None


def upgrade():
    op.get_bind().exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("upgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )


def downgrade():
    raise ValueError("Invitation history must be retained; use forward repair")
