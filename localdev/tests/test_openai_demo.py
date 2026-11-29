"""Manual launcher boundaries; no Docker, provider calls, or retained target writes."""

import csv
import json

import pytest
from localdev import openai_demo as demo


def test_restart_keeps_run_identity_and_does_not_reset_limits(tmp_path):
    first = demo.selection(tmp_path, "2", 48)
    second = demo.selection(tmp_path, "2", 48)
    assert first == second
    assert first.prompt_version == "matching-prompt-v2"
    assert first.limits.case_requests == 8
    assert first.limits.input_tokens == 32768
    assert not (tmp_path / "matching-run.json").stat().st_mode & 0o077
    with pytest.raises(demo.DemoError, match="Existing demo limits differ"):
        demo.selection(tmp_path, "20", 48)
    with pytest.raises(demo.DemoError):
        demo.selection(tmp_path, "2", 100)


def test_explicit_limits_reject_invalid_configuration_before_file_creation(tmp_path):
    with pytest.raises(ValueError):
        demo.selection(tmp_path, "0", 48)
    assert not (tmp_path / "matching-run.json").exists()


@pytest.mark.parametrize("disabled", [False, True])
def test_csv_lane_preserves_authorization_and_explicit_rollback(
    tmp_path, monkeypatch, disabled
):
    for name in (
        "COMPOSE_FILE",
        "COMPOSE_PROJECT_NAME",
        "SYNCRAI_CONFIG_DIR",
        "SYNCRAI_LARGE_CSV_ENABLED",
        "SYNCRAI_WORKFLOW_CSV_ENABLED",
    ):
        monkeypatch.delenv(name, raising=False)
    if disabled:
        monkeypatch.setenv("SYNCRAI_LARGE_CSV_ENABLED", "false")
    config = demo.selection(tmp_path, "2", 48)
    original = config.model_dump_json()
    env = demo.environment(config)
    assert env["SYNCRAI_LARGE_CSV_ENABLED"] == ("false" if disabled else "true")
    assert env["SYNCRAI_WORKFLOW_CSV_ENABLED"] == "true"
    assert env["SYNCRAI_MATCHING_CONFIGURATION"] == original
    assert config.model_dump_json() == original
    assert config.run_requests == 48 and str(config.run_spend_usd) == "2"
    assert config.limits.registry_cases == 3


@pytest.mark.parametrize(
    "selector", ["COMPOSE_FILE", "COMPOSE_PROJECT_NAME", "SYNCRAI_CONFIG_DIR"]
)
def test_demo_cannot_be_redirected_to_another_target(tmp_path, monkeypatch, selector):
    for name in ("COMPOSE_FILE", "COMPOSE_PROJECT_NAME", "SYNCRAI_CONFIG_DIR"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv(selector, "other-target")
    config = demo.selection(tmp_path, "2", 48)
    with pytest.raises(demo.DemoError, match="fixed demo target"):
        demo.environment(config)


def test_demo_files_are_true_supported_insufficient_exact_inputs(tmp_path):
    demo.files(tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == [
        "invoice.csv",
        "po.csv",
        "receipt.csv",
        "supplier.csv",
    ]
    with (tmp_path / "invoice.csv").open() as stream:
        rows = list(csv.DictReader(stream))
    assert len(rows) == 3
    assert (
        rows[0]["supplier_id"] != "SUP-1"
        and rows[0]["supplier_name"] == "Synthetic Supply"
    )
    assert all(
        not rows[1][k]
        for k in (
            "supplier_name",
            "remit_to_address",
            "po_number",
            "po_line_number",
            "item_code",
        )
    )
    assert rows[2]["supplier_id"] == "SUP-1" and rows[2]["po_number"] == "PO-1"
    assert not {"expected_outcome", "labels", "ground_truth"} & set(rows[0])


def test_no_budget_flags_cannot_start_services(monkeypatch):
    import sys

    monkeypatch.setattr(sys, "argv", ["openai-demo", "up"])
    monkeypatch.setattr(
        demo.subprocess,
        "run",
        lambda *a, **k: pytest.fail("services started without explicit limits"),
    )
    with pytest.raises(SystemExit, match="requires explicit"):
        demo.main()


def test_setup_prepares_ui_but_never_uploads_or_dispatches_a_model(
    tmp_path, monkeypatch, capsys
):
    for name in ("COMPOSE_FILE", "COMPOSE_PROJECT_NAME", "SYNCRAI_CONFIG_DIR"):
        monkeypatch.delenv(name, raising=False)
    private = tmp_path / "private"
    private.mkdir()
    monkeypatch.setattr(demo, "CONTROL", private)
    monkeypatch.setattr(demo, "OUTPUT", tmp_path / "files")
    monkeypatch.setattr(
        demo, "dotenv_values", lambda p: {"OPENAI_API_KEY": "private-test-key-canary"}
    )
    commands = []
    monkeypatch.setattr(demo.subprocess, "run", lambda cmd, **kw: commands.append(cmd))
    policies = []
    monkeypatch.setattr(demo, "policy", lambda env: policies.append(env))
    calls = []

    def healthy(url, **kwargs):
        calls.append(url)
        return demo.httpx.Response(200)

    monkeypatch.setattr(demo.httpx, "get", healthy)
    config = demo.selection(private, "2", 48)
    env = demo.environment(config)
    demo.up(config, env)
    assert commands[0] == [str(demo.ROOT / "scripts/demo.sh"), "accounts"]
    assert all("xsyncrai-demo" in cmd for cmd in commands[1:])
    assert any("sync-worker" in cmd and "up" in cmd for cmd in commands)
    assert len(policies) == 1
    assert calls == ["http://127.0.0.1:8010/health/validation"]
    assert (private / "matching-openai-key").read_text() == "private-test-key-canary"
    assert not (private / "matching-openai-key").stat().st_mode & 0o077
    assert "private-test-key-canary" not in capsys.readouterr().out
    assert "private-test-key-canary" not in json.dumps(commands)
