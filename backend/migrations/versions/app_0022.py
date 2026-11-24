"""Fenced PDF structural preparation; explicit deployment only."""

from pathlib import Path

from alembic import op

revision = "app_0022"
down_revision = "app_0021"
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
        raise ValueError("PDF downgrade requires a harness-owned target")
    c.exec_driver_sql("SET LOCAL ROLE xs_gate")
    populated = c.exec_driver_sql(
        "SELECT EXISTS(SELECT 1 FROM app.pdf_preparation_work) "
        "OR EXISTS(SELECT 1 FROM app.pdf_interpretations)"
    ).scalar()
    c.exec_driver_sql("SET LOCAL ROLE xs_app_owner")
    if populated:
        raise ValueError("PDF history must be retained; use forward repair")
    c.exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("downgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )
