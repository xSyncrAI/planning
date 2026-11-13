"""Opt-in synchronous transactions; diagnostic startup does not import this module."""

from contextlib import contextmanager

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

ROLES = {"app": "xs_app", "auth": "xs_auth", "client": "xs_client", "sync": "xs_sync"}
CONTEXT_KEYS = {"organization_id", "user_id", "upload_session_id"}


class DatabaseSettings(BaseModel):
    model_config = ConfigDict(hide_input_in_errors=True)
    url: SecretStr = Field(repr=False)
    capability: str

    @field_validator("url")
    @classmethod
    def valid_url(cls, value):
        try:
            parsed = make_url(value.get_secret_value())
            valid = (
                parsed.drivername == "postgresql+psycopg"
                and parsed.host
                and parsed.database
                and parsed.username
                and parsed.password
            )
        except Exception:
            valid = False
        if not valid:
            raise ValueError("Explicit PostgreSQL target and credentials required")
        return value

    @field_validator("capability")
    @classmethod
    def valid_capability(cls, value):
        if value not in ROLES:
            raise ValueError("Unsupported service database capability")
        return value


def make_engine(settings):
    return create_engine(
        settings.url.get_secret_value(),
        echo=False,
        hide_parameters=True,
        pool_size=1,
        max_overflow=0,
        pool_pre_ping=True,
    )


@contextmanager
def transaction(engine, settings, *, deadline=None, read_snapshot=False, **scope):
    if not set(scope) <= CONTEXT_KEYS:
        raise ValueError("Unsupported transaction scope")
    role = ROLES[
        settings.capability
    ]  # Server-side fixed identifier, never browser input.
    with engine.begin() as connection:
        if read_snapshot:
            connection.exec_driver_sql(
                "SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"
            )
        if deadline is not None:
            import time

            raw = connection.connection.driver_connection
            raw.deadline = deadline
            if time.monotonic() >= deadline:
                raise ValueError("Database operation deadline exceeded")
        if connection.scalar(
            text(
                "SELECT rolsuper OR rolbypassrls FROM pg_roles "
                "WHERE rolname=session_user"
            )
        ):
            raise ValueError("Runtime cannot use an administrative login")
        connection.exec_driver_sql("SET LOCAL ROLE " + role)
        for name, value in scope.items():
            connection.execute(
                text("SELECT set_config(:name,:value,true)"),
                {"name": "xsyncrai." + name, "value": str(value)},
            )
        yield connection
