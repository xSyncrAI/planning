"""Explicit evaluation Alembic context; no application startup import."""

import os
from pathlib import Path
from runpy import run_path

from alembic import context
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

SCHEMA = "evaluation"
OWNER = "xs_eval_owner"
ENV_NAME = "SYNCRAI_EVALUATION_MIGRATION_URL"


def run():
    config = context.config
    target = config.attributes.get("database_url") or os.environ.get(ENV_NAME)
    if not target:
        raise ValueError("Explicit service migration target required")
    url = make_url(target) if isinstance(target, str) else target
    if (
        url.drivername != "postgresql+psycopg"
        or not url.host
        or not url.database
        or not url.username
        or not url.password
    ):
        raise ValueError("Explicit PostgreSQL Psycopg target and credentials required")
    engine = create_engine(url, poolclass=NullPool, echo=False, hide_parameters=True)
    try:
        with engine.begin() as connection:
            if connection.scalar(
                text("SELECT rolsuper FROM pg_roles WHERE rolname=session_user")
            ):
                raise ValueError("Migrations require a non-superuser migration login")
            connection.execute(
                text("SELECT pg_advisory_xact_lock(:key)"), {"key": 55150063}
            )
            connection.exec_driver_sql("SET LOCAL ROLE xs_eval_owner")
            found = connection.scalar(
                text(
                    "SELECT pg_get_userbyid(nspowner) FROM pg_namespace "
                    "WHERE nspname=:schema"
                ),
                {"schema": SCHEMA},
            )
            if found is None:
                if not config.attributes.get("initialize"):
                    raise ValueError(
                        "Schema missing: run explicit administrative initialization"
                    )
                connection.exec_driver_sql(
                    "CREATE SCHEMA evaluation AUTHORIZATION xs_eval_owner"
                )
                connection.exec_driver_sql(
                    "REVOKE ALL ON SCHEMA evaluation FROM PUBLIC"
                )
            elif found != OWNER:
                raise ValueError("Unexpected schema owner")
            tables = set(
                connection.scalars(
                    text("SELECT tablename FROM pg_tables WHERE schemaname=:schema"),
                    {"schema": SCHEMA},
                )
            )
            if tables and "alembic_version" not in tables:
                raise ValueError(
                    "Unversioned schema: adoption or rebuild required; never auto-stamp"
                )
            validate = run_path(str(Path(__file__).with_name("catalog_check.py")))[
                "validate"
            ]
            if "alembic_version" in tables:
                validate(connection, SCHEMA)
            context.configure(
                connection=connection,
                target_metadata=None,
                version_table_schema=SCHEMA,
                compare_type=True,
            )
            context.run_migrations()
            if connection.scalar(
                text("SELECT to_regclass(:name)"), {"name": SCHEMA + ".alembic_version"}
            ):
                validate(connection, SCHEMA)
    finally:
        engine.dispose()
