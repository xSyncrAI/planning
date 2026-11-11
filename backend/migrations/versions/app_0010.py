"""Versioned structured evidence normalization; explicit deployment only."""

from pathlib import Path

from alembic import op

revision = "app_0010"
down_revision = "app_0009"
branch_labels = None
depends_on = None


def upgrade():
    for name in ("upgrade.sql", "helpers.sql", "publish.sql"):
        op.get_bind().exec_driver_sql(
            Path(__file__).with_suffix("").joinpath(name).read_text(),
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
        raise ValueError("Normalization downgrade requires a harness-owned target")
    connection.exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("downgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )
