"""Lifecycle boundaries and expected-error classification for connectivity smoke."""

import subprocess
import sys
from unittest.mock import Mock

import pytest
from localdev import connectivity_admin as admin
from localdev import connectivity_smoke as smoke


def test_environment_discards_external_targets(monkeypatch):
    for key in (
        "COMPOSE_PROJECT_NAME",
        "COMPOSE_FILE",
        "SYNCRAI_CONFIG_DIR",
        "PGHOST",
        "XS_ACCEPTANCE_ORIGIN",
        "NODE_OPTIONS",
        "PLAYWRIGHT_BROWSERS_PATH",
    ):
        monkeypatch.setenv(key, "external")
        assert key not in smoke.environment()


def test_external_target_argument_refused(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["smoke", "--project", "developer"])
    with pytest.raises(SystemExit) as exc:
        smoke.main()
    assert exc.value.code == 2


def test_timeout_reaps_process_group():
    process = subprocess.Popen(
        [sys.executable, "-c", "import time;time.sleep(30)"], start_new_session=True
    )
    smoke.terminate(process)
    assert process.poll() is not None


def test_partial_startup_cleanup_is_scoped(monkeypatch):
    h = smoke.Harness()
    h.created = True
    calls = []
    monkeypatch.setattr(h, "compose", lambda *a, **k: calls.append(a))
    monkeypatch.setattr(h, "command", lambda a, **k: calls.append(a) or "")
    h.cleanup()
    assert calls[0] == ("down", "--volumes", "--remove-orphans", "--timeout", "5")
    assert all("label=com.docker.compose.project=" + h.project in c for c in calls[1:])
    assert not h.private.exists()


def test_cleanup_failure_preserves_private_context(monkeypatch):
    h = smoke.Harness()
    h.created = True
    monkeypatch.setattr(h, "compose", Mock(side_effect=smoke.Failure("cleanup")))
    with pytest.raises(smoke.Failure):
        h.cleanup()
    assert h.private.exists()
    h.created = False
    h.cleanup()


def test_interruption_raises_for_cleanup():
    with pytest.raises(KeyboardInterrupt):
        smoke.interrupted(2, None)


def test_command_deadline_terminates_child():
    h = smoke.Harness()
    try:
        with pytest.raises(smoke.Failure, match="deadline"):
            h.command(
                [sys.executable, "-c", "import time;time.sleep(30)"], timeout=0.05
            )
        assert h.children[-1].poll() is not None
    finally:
        h.cleanup()


@pytest.mark.parametrize(
    "error,code,label",
    [
        (admin.MigrationMismatch(), 3, "migration_mismatch"),
        (admin.psycopg.OperationalError("private address"), 4, "database_unavailable"),
        (
            admin.psycopg.errors.InvalidPassword("private password"),
            1,
            "unexpected_error",
        ),
        (ValueError("secret"), 1, "unexpected_error"),
    ],
)
def test_expected_errors_are_not_any_nonzero(monkeypatch, capsys, error, code, label):
    monkeypatch.setattr(admin, "database", Mock(side_effect=error))
    assert admin.main("database") == code
    output = capsys.readouterr().out
    assert label in output
    assert "private" not in output and "secret" not in output


def test_missing_browser_fails_before_resource_creation(monkeypatch):
    monkeypatch.setattr(sys, "version_info", (3, 13))

    def check(command, **kwargs):
        if "--preflight" in command:
            raise subprocess.CalledProcessError(1, command)

    monkeypatch.setattr(smoke.subprocess, "run", check)
    with pytest.raises(smoke.Failure, match="Prerequisites"):
        smoke.preflight()


def test_parent_rejects_wrong_failure_class(monkeypatch):
    h = smoke.Harness()
    try:
        monkeypatch.setattr(
            h, "compose", lambda *a, **k: '{"result":"unexpected_error"}'
        )
        with pytest.raises(smoke.Failure, match="unexpected admin"):
            h.admin("database", "database_unavailable", 4)
    finally:
        h.cleanup()
