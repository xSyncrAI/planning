import json
import subprocess
import sys
from pathlib import Path

import pytest
from database.settings import Target


def test_profile_secrets_and_safe_repeat(tmp_path):
    target = Target.generate("127.0.0.1", 5432, "demo")
    path = tmp_path / ".env.database-test.json"
    target.save(path)
    assert path.stat().st_mode & 0o077 == 0
    assert Target.load(path).credentials == target.credentials
    assert all(c["password"] not in repr(target) for c in target.credentials.values())
    with pytest.raises(FileExistsError):
        target.save(path)
    assert Target.load(path).credentials == target.credentials


def test_explicit_target_and_private_file(tmp_path):
    with pytest.raises(ValueError):
        Target.generate("", 0, "")
    target = Target.generate("127.0.0.1", 5432, "demo")
    with pytest.raises(ValueError):
        target.save(tmp_path / "tracked.json")
    path = tmp_path / ".env.database-test.json"
    target.save(path)
    path.chmod(0o644)
    with pytest.raises(ValueError):
        Target.load(path)


def test_no_mutable_doc_loading_and_asset_fingerprints():
    root = Path(__file__).resolve().parents[2]
    manifest = json.loads((root / "database/baseline-manifest.json").read_text())
    import hashlib

    for path, entry in manifest["assets"].items():
        assert hashlib.sha256((root / path).read_bytes()).hexdigest() == entry["sha256"]
    for folder in ["backend", "agentic-workflow", "database/evaluation"]:
        for revision in (root / folder / "migrations/versions").glob("*.py"):
            assert "docs/architecture/ddl" not in revision.read_text()


def test_cli_errors_do_not_dump_secrets(tmp_path):
    p = tmp_path / ".env.database-invalid.json"
    p.write_text('{"secret":"never-print-this-secret"}')
    p.chmod(0o600)
    run = subprocess.run(
        [sys.executable, "-m", "database.manage", "bootstrap", "--config", str(p)],
        capture_output=True,
        text=True,
    )
    assert run.returncode == 1
    assert "never-print-this-secret" not in run.stdout + run.stderr


@pytest.mark.parametrize("folder", ["backend", "agentic-workflow"])
def test_make_requires_explicit_profile(folder):
    root = Path(__file__).resolve().parents[2]
    result = subprocess.run(
        ["make", "db-current", "DB_CONFIG="],
        cwd=root / folder,
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "DB_CONFIG is required" in result.stdout


def test_verification_refuses_external_target():
    result = subprocess.run(
        [sys.executable, "-m", "database.verify", "--target", "xsyncrai-postgres"],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode != 0
    assert "accepts no external target" in result.stderr
