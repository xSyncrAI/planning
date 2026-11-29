"""Disposable inputs only. No default private held-out root is ever accessed."""

import copy
import json
import os
from pathlib import Path

import pytest

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.__main__ import main
from synthetic.evaluation.config import Configuration
from synthetic.evaluation.private import PrivateStore, guard_root


def test_config_explicit_and_round_trip(configuration):
    assert Configuration.parse(configuration).as_dict() == configuration
    for key, value in [
        ("repetitions", True),
        ("timeout_seconds", 0),
        ("spend_ceiling_usd", "NaN"),
        ("organization_id", "bad"),
        ("providers", []),
        ("scoring_version", "future"),
    ]:
        with pytest.raises(EvaluationError):
            Configuration.parse({**configuration, key: value})
    with pytest.raises(EvaluationError):
        Configuration.parse({**configuration, "secret": "never accepted"})


def test_heldout_requires_attestation_rehearsal_provider_and_budget(configuration):
    raw = copy.deepcopy(configuration)
    raw["cohort"] = "independent_heldout"
    with pytest.raises(EvaluationError):
        Configuration.parse(raw)
    raw.update(independence_attested=True, rehearsal_digest="a" * 64, spend_ceiling_usd="1")
    raw["providers"][0].update(provider="openai", model="explicit-model", reserve_per_attempt_usd="0.1")
    assert Configuration.parse(raw).cohort == "independent_heldout"


def test_store_owner_only_exclusive_and_contained(tmp_path):
    store = PrivateStore(tmp_path / "run", create=True)
    store.write("config.json", {"private": "retained"})
    assert store.read("config.json") == {"private": "retained"}
    assert (store.root.stat().st_mode & 0o777) == 0o700
    assert ((store.root / "config.json").stat().st_mode & 0o777) == 0o600
    with pytest.raises(EvaluationError, match="artifact_exists"):
        store.write("config.json", {})
    with pytest.raises(EvaluationError, match="invalid_artifact_name"):
        store.write("../escape", {})


@pytest.mark.parametrize("kind", ["root", "parent", "child", "dangling"])
def test_symlinks_rejected_without_chmod(tmp_path, kind):
    real = tmp_path / "real"
    real.mkdir(mode=0o700)
    root = tmp_path / "run"
    if kind == "root":
        root.symlink_to(real, target_is_directory=True)
    elif kind == "parent":
        root.symlink_to(real, target_is_directory=True)
        root = root / "nested"
    else:
        root.mkdir(mode=0o700)
        (root / "link").symlink_to(real if kind == "child" else tmp_path / "missing")
    before = real.stat().st_mode
    with pytest.raises(EvaluationError, match="unsafe_symlink"):
        guard_root(root, create=True)
    assert real.stat().st_mode == before


@pytest.mark.parametrize("kind", ["directory", "file", "fifo"])
def test_unsafe_permissions_and_types(tmp_path, kind):
    root = tmp_path / "run"
    root.mkdir(mode=0o700)
    if kind == "directory":
        root.chmod(0o755)
    elif kind == "file":
        (root / "data").write_text("private")
        (root / "data").chmod(0o644)
    else:
        os.mkfifo(root / "pipe", 0o600)
    with pytest.raises(EvaluationError):
        guard_root(root)


def test_placement_rejects_repo_cohort_mount_and_ancestor(tmp_path):
    repo = Path(__file__).resolve().parents[3]
    for root, forbidden in [
        (repo / "output/new-run", ()),
        (tmp_path / "sealed/run", (tmp_path / "sealed",)),
        (tmp_path, (tmp_path / "sealed",)),
        (tmp_path / "mount/run", (tmp_path / "mount",)),
    ]:
        with pytest.raises(EvaluationError, match="unsafe_run_placement"):
            guard_root(root, forbidden=forbidden, create=True)
    assert not (tmp_path / "sealed").exists()


def test_cli_errors_are_redacted(tmp_path, configuration, capsys):
    config = tmp_path / "secret-value.json"
    config.write_text(json.dumps({**configuration, "spend_ceiling_usd": "private-secret"}))
    assert (
        main(
            [
                "check-config",
                "--config",
                str(config),
                "--run-root",
                str(tmp_path / "run"),
                "--cohort-root",
                str(tmp_path / "cohort"),
            ]
        )
        == 2
    )
    output = capsys.readouterr()
    assert "private-secret" not in output.err
    assert str(tmp_path) not in output.err


def test_valid_cli_and_configured_mount(tmp_path, configuration, capsys, monkeypatch):
    config = tmp_path / "config.json"
    config.write_text(json.dumps(configuration))
    run = tmp_path / "run"
    run.mkdir(mode=0o700)
    args = ["check-config", "--config", str(config), "--run-root", str(run), "--cohort-root", str(tmp_path / "cohort")]
    assert main(args) == 0
    assert capsys.readouterr().out == "configuration_valid\n"
    monkeypatch.setenv("SYNCRAI_CONFIG_DIR", str(tmp_path))
    assert main(args) == 2
    assert "unsafe_run_placement" in capsys.readouterr().err


def test_immutable_atomic_artifact_rebuild_and_conflict(tmp_path, monkeypatch):
    store = PrivateStore(tmp_path / "run", create=True)
    assert store.put("score.json", {"stable": 1})
    assert not store.put("score.json", {"stable": 1})
    with pytest.raises(EvaluationError, match="artifact_content_conflict"):
        store.put("score.json", {"stable": 2})
    assert not list(store.root.glob(".tmp-*"))

    def crash(*args, **kwargs):
        raise OSError("simulated link failure")

    monkeypatch.setattr("os.link", crash)
    with pytest.raises(OSError):
        store.write("new.json", {"whole": "artifact"})
    assert not (store.root / "new.json").exists()
    assert not list(store.root.glob(".tmp-*"))
