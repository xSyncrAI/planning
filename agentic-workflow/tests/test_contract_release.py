"""Independent workflow checks detect stale local artifacts."""

import shutil
from pathlib import Path

import pytest

from src.contracts import check


def test_independent_release_and_stale_copy(tmp_path, monkeypatch):
    source = Path(__file__).parents[1] / "contracts"
    shutil.copytree(source, tmp_path / "contracts")
    monkeypatch.setattr(check, "SERVICE", tmp_path)
    check.main()
    version = (tmp_path / "contracts/CURRENT").read_text().strip()
    path = tmp_path / "contracts/releases" / version / "application.openapi.json"
    path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="application.openapi.json"):
        check.main()
