import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from src.apis import create_app
from src.config import Settings


@pytest.fixture(autouse=True)
def isolated_configuration(monkeypatch, tmp_path):
    for name in ("SYNCRAI_APP_NAME", "SYNCRAI_ENVIRONMENT", "SYNCRAI_DEBUG"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)


@pytest.mark.parametrize("path", ["/health", "/health/live"])
def test_health(path):
    with TestClient(create_app(Settings(_env_file=None))) as client:
        response = client.get(path)
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


@pytest.mark.parametrize(
    ("name", "value"),
    [
        ("SYNCRAI_ENVIRONMENT", "invalid"),
        ("SYNCRAI_APP_NAME", ""),
        ("SYNCRAI_DEBUG", "not-a-boolean"),
    ],
)
def test_invalid_configuration_prevents_startup(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        create_app()


def test_default_configuration():
    app = create_app()
    assert app.openapi()["info"]["title"] == "xSyncrAI API"
    assert app.state.settings.environment == "local"
    assert app.debug is False


def test_optional_environment_file(tmp_path):
    (tmp_path / ".env").write_text(
        "SYNCRAI_APP_NAME=File API\nSYNCRAI_ENVIRONMENT=test\nSYNCRAI_DEBUG=true\n"
    )
    app = create_app()
    assert app.openapi()["info"]["title"] == "File API"
    assert app.state.settings.environment == "test"
    assert app.debug is True


def test_process_environment_overrides_file(monkeypatch, tmp_path):
    (tmp_path / ".env").write_text("SYNCRAI_APP_NAME=File API\n")
    monkeypatch.setenv("SYNCRAI_APP_NAME", "Environment API")
    assert create_app().openapi()["info"]["title"] == "Environment API"


@pytest.mark.parametrize("title", ["xSyncrAI API", "Configured API"])
def test_api_discovery(title):
    with TestClient(create_app(Settings(app_name=title))) as client:
        docs = client.get("/docs")
        schema = client.get("/openapi.json")
    assert docs.status_code == 200
    assert "text/html" in docs.headers["content-type"]
    assert "/openapi.json" in docs.text
    assert schema.status_code == 200
    assert schema.json()["info"]["title"] == title
    for path in ("/health", "/health/live"):
        assert "get" in schema.json()["paths"][path]
