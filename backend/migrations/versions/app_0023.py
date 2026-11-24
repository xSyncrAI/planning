"""Owner PDF readiness and pending case publication; explicit deployment only."""

from pathlib import Path

from alembic import op

revision = "app_0023"
down_revision = "app_0022"
branch_labels = None
depends_on = None


def upgrade():
    for name in ("upgrade.sql", "helpers.sql", "publish.sql"):
        op.get_bind().exec_driver_sql(
            Path(__file__).with_suffix("").joinpath(name).read_text(),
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
        raise ValueError("PDF publication downgrade requires a harness-owned target")
    c.exec_driver_sql("SET LOCAL ROLE xs_gate")
    populated = c.exec_driver_sql(
        "SELECT EXISTS(SELECT 1 FROM app.analysis_requests "
        "WHERE input_payload->'configuration' ? 'extraction')"
    ).scalar()
    c.exec_driver_sql("SET LOCAL ROLE xs_app_owner")
    if populated:
        raise ValueError("PDF request history must be retained; use forward repair")
    c.exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("downgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )
