"""Safety properties of private setup and dependency failure handling."""

import json
import stat

import pytest
from localdev import manage
from localdev.audit import audit


def configure(monkeypatch, tmp_path):
    monkeypatch.setattr(manage, "PRIVATE", tmp_path)
    monkeypatch.setattr(manage, "PROFILE", tmp_path / ".env.database-compose.json")


def test_prepare_is_private_repeatable_and_separates_capabilities(
    monkeypatch, tmp_path
):
    configure(monkeypatch, tmp_path)
    manage.prepare()
    original = {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    manage.prepare()
    assert original == {p.name: p.read_bytes() for p in tmp_path.iterdir()}
    assert stat.S_IMODE(tmp_path.stat().st_mode) == 0o700
    assert all(
        stat.S_IMODE(p.stat().st_mode)
        == (
            0o644
            if p.name
            in {
                "api-auth.json",
                "api-app.json",
                "runtime-workflow.json",
                "runtime-sync.json",
                "workflow-service-secret",
            }
            else 0o600
        )
        for p in tmp_path.iterdir()
    )
    profile = manage.target()
    for purpose in manage.CAPABILITIES:
        value = json.loads((tmp_path / f"{purpose}.json").read_text())
        assert value["username"] == profile.credentials[purpose]["username"]
        assert "credentials" not in value
        assert not any("migration" in key for key in value)


def test_wrong_target_is_rejected_before_connection(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    manage.Target.generate("other-database", 5432, "xsyncrai").save(manage.PROFILE)
    with pytest.raises(ValueError, match="must target"):
        manage.target()


def test_scanner_failure_never_becomes_clean_verdict(monkeypatch):
    monkeypatch.setattr(manage, "scan", lambda *args: "stream: ERROR")
    with pytest.raises(ValueError, match="Scanner unavailable"):
        manage.scanner_check(0)


def test_sentinel_refuses_ordinary_profile(monkeypatch, tmp_path):
    configure(monkeypatch, tmp_path)
    with pytest.raises(ValueError, match="disposable"):
        manage.sentinel("seed")


def test_live_audit_rejects_public_binding():
    container = {
        "Config": {"Labels": {"com.docker.compose.service": "frontend"}, "Env": []},
        "HostConfig": {"PortBindings": {"5173/tcp": [{"HostIp": "0.0.0.0"}]}},
        "Mounts": [],
    }
    with pytest.raises(AssertionError, match="Non-loopback"):
        audit([container])
