"""Atomic owner intake finalization; explicit deployment only."""

from pathlib import Path

from alembic import op

revision = "app_0012"
down_revision = "app_0011"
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
        raise ValueError("Finalization downgrade requires a harness-owned target")
    if connection.exec_driver_sql(
        "SELECT EXISTS(SELECT 1 FROM app.batch_finalizations)"
    ).scalar():
        raise ValueError(
            "Finalization history must be retained; use a forward correction"
        )
    connection.exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("downgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )
