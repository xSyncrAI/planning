"""Transaction-bound owner business authorization."""

from pathlib import Path

from alembic import op

revision = "app_0007"
down_revision = "app_0006"
branch_labels = None
depends_on = None


def upgrade():
    op.get_bind().exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("upgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )


def downgrade():
    connection = op.get_bind()
    token = op.get_context().config.attributes.get("disposable_token")
    marker = connection.exec_driver_sql(
        "SELECT shobj_description(oid,'pg_database') FROM pg_database "
        "WHERE datname=current_database()"
    ).scalar()
    if not token or marker != "xsyncrai-disposable:" + token:
        raise ValueError(
            "Authorization downgrade requires a harness-owned disposable target"
        )
    connection.exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("downgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )
