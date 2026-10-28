import os

import pytest


@pytest.fixture
def payload():
    return {
        "schema_version": "1.0",
        "request_id": "526d8384-f5ab-4c27-99d3-e4cdf76cce9b",
        "message": "  Hello   xSyncrAI  ",
    }


@pytest.fixture(autouse=True)
def isolated_configuration(monkeypatch, tmp_path):
    for name in os.environ:
        if name.startswith(("SYNCRAI_", "LANGCHAIN_", "LANGSMITH_")):
            monkeypatch.delenv(name, raising=False)
    monkeypatch.chdir(tmp_path)
