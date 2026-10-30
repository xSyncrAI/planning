"""Immutable reviewed 005 baseline: app_0002."""

from pathlib import Path

from alembic import context, op
from sqlalchemy import text

revision = "app_0002"
down_revision = "app_0001"
branch_labels = None
depends_on = None


def execute_asset(name):
    # Psycopg simple-query execution preserves entire PL/pgSQL bodies.
    sql = Path(__file__).with_suffix("") / name
    op.get_bind().exec_driver_sql(
        sql.read_text(), execution_options={"no_parameters": True}
    )


def upgrade():
    execute_asset("upgrade.sql")


def downgrade():
    token = context.config.attributes.get("disposable_token")
    marker = op.get_bind().scalar(
        text(
            "SELECT shobj_description(oid,'pg_database') FROM pg_database "
            "WHERE datname=current_database()"
        )
    )
    if not token or marker != "xsyncrai-disposable:" + token:
        raise ValueError(
            "Destructive baseline downgrade requires a verified disposable target"
        )
    execute_asset("downgrade.sql")
