"""Intake audit and field provenance; explicit deployment only."""

from pathlib import Path

from alembic import op

revision = "app_0011"
down_revision = "app_0010"
branch_labels = None
depends_on = None


def upgrade():
    for name in ("upgrade.sql",):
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
        raise ValueError("Provenance downgrade requires a harness-owned target")
    connection.exec_driver_sql(
        Path(__file__).with_suffix("").joinpath("downgrade.sql").read_text(),
        execution_options={"no_parameters": True},
    )

    # Restore the exact baseline checks after removing intake-only targets.
    import json

    catalog = json.loads(
        Path(__file__).with_name("app_0010").joinpath("catalog.json").read_text()
    )
    for row in catalog["constraints"]:
        schema, table, name, kind, definition = json.loads(row)
        if (
            table == "field_provenance"
            and kind == "c"
            and ("num_nonnulls" in definition or "location_kind =" in definition)
        ):
            connection.exec_driver_sql(
                'ALTER TABLE app.field_provenance ADD CONSTRAINT "'
                + name
                + '" '
                + definition,
                execution_options={"no_parameters": True},
            )
