import pytest
from pydantic import ValidationError

from src.database import DatabaseSettings, make_engine


def test_explicit_configuration_and_secret_redaction():
    secret = "synthetic-secret-must-not-be-printed"
    settings = DatabaseSettings(
        url=f"postgresql+psycopg://runtime:{secret}@127.0.0.1:5432/demo",
        capability="workflow",
    )
    assert secret not in repr(settings)
    engine = make_engine(settings)  # No connection or startup dependency.
    engine.dispose()


@pytest.mark.parametrize(
    "url",
    ["sqlite:///demo", "postgresql+psycopg://localhost/demo", "invalid-secret-value"],
)
def test_invalid_targets_are_redacted(url):
    with pytest.raises(ValidationError) as exc:
        DatabaseSettings(url=url, capability="workflow")
    assert url not in str(exc.value)


def test_unknown_capability_rejected():
    with pytest.raises(ValidationError):
        DatabaseSettings(
            url="postgresql+psycopg://u:synthetic@localhost/demo", capability="xs_gate"
        )
