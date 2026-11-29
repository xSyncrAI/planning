"""Fail-closed acceptance coverage, reporting and lifecycle contracts."""

import copy
import importlib
import json
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest
from jsonschema.exceptions import ValidationError
from localdev.owner_acceptance import evidence, manifest, resources, runtime

runner = importlib.import_module("localdev.owner_acceptance.__main__")


def test_coverage_exact_and_064_independent():
    data = manifest.load()
    assert len(data["stories"]) == 60
    assert "xSyncrAI-077" in {r["id"] for r in data["stories"]}
    assert "xSyncrAI-064" not in {r["id"] for r in data["stories"]}


@pytest.mark.parametrize(
    "mutation", ["missing", "duplicate", "unknown", "empty", "class", "version"]
)
def test_invalid_manifest_rejected(tmp_path, mutation):
    data = manifest.load()
    if mutation == "missing":
        data["stories"].pop()
    elif mutation == "duplicate":
        data["stories"].append(data["stories"][0])
    elif mutation == "unknown":
        data["stories"][0]["assertions"] = ["not-known"]
    elif mutation == "empty":
        data["stories"][0]["assertions"] = []
    elif mutation == "class":
        data["assertions"]["A01.required"]["evidence_class"] = "historical-pass"
    else:
        data["version"] = "future"
    path = tmp_path / "coverage.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        manifest.load(path)


def report():
    value = {
        "version": "owner-acceptance-v1",
        "run_id": "xs069-" + "a" * 32,
        "mode": "full",
        "cleanup": "passed",
        "resources": [{"kind": "container", "status": "passed"}],
        "sentinel": "preserved",
        "temporary_credentials": "removed",
        "status": "passed",
        "paid_calls": 0,
        "provider_mode": "offline",
        "limitations": [],
        "source_before": {
            "revision": "a" * 40,
            "dirty": True,
            "sha256": "b" * 64,
            "files": 1,
        },
        "stages": {key: {"status": "passed"} for key in manifest.STAGES},
        "assertions": {
            key: dict(row, status="passed")
            for key, row in manifest.load()["assertions"].items()
        },
    }
    value["source_after"] = dict(value["source_before"])
    return value


@pytest.mark.parametrize(
    "mutation", ["partial", "cleanup", "changed", "pending", "paid"]
)
def test_incomplete_result_never_passes(mutation):
    value = report()
    if mutation == "partial":
        value["mode"] = "diagnostic"
    elif mutation == "cleanup":
        value["cleanup"] = "failed"
    elif mutation == "changed":
        value["source_after"]["sha256"] = "c" * 64
    elif mutation == "pending":
        value["stages"]["A05"]["status"] = "not-run"
    else:
        value["paid_calls"] = 1
    with pytest.raises((ValueError, ValidationError)):
        runner.validate_report(value)
    runner.validate_report(report())


def test_offline_environment_scrubs_secrets_and_targets():
    env = runtime.offline_environment(
        {
            "PATH": "tools",
            "OPENAI_API_KEY": "secret",
            "ANTHROPIC_API_KEY": "secret",
            "SYNCRAI_CONFIG_DIR": "retained",
            "XS_FIXTURE": "private",
            "XSYNCRAI_OPERATOR_ROOT": "retained",
            "COMPOSE_FILE": "live",
            "DATABASE_URL": "secret",
            "PGPASSWORD": "secret",
        }
    )
    assert env["PATH"] == "tools"
    assert not any("secret" in value or "retained" in value for value in env.values())


def test_evidence_cannot_escape_run_root(monkeypatch, tmp_path):
    monkeypatch.setenv("XS_ACCEPTANCE_EVIDENCE", str(tmp_path))
    with pytest.raises(ValueError):
        evidence.evidence_path(evidence.ROOT / "tasks/evidence/old")


def test_registry_exact_owned_cleanup_and_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("XS_ACCEPTANCE_REGISTRY", str(tmp_path))
    monkeypatch.setattr(
        resources,
        "project_inventory",
        lambda _: {"containers": [], "volumes": [], "networks": []},
    )
    resources.register("compose", "owned-exact")
    calls = []

    def inventory(name):
        assert name == "owned-exact"
        return {"containers": ["id"], "volumes": [], "networks": []}

    monkeypatch.setattr(resources, "project_inventory", inventory)
    monkeypatch.setattr(resources, "docker", lambda *args: calls.append(args))
    monkeypatch.setattr(resources, "assert_project_removed", lambda name: None)
    rows, clean = resources.cleanup_registry(tmp_path)
    assert clean and rows[0]["status"] == "passed"
    assert calls == [("rm", "-f", "id")]
    monkeypatch.setattr(
        resources,
        "assert_project_removed",
        lambda _: (_ for _ in ()).throw(RuntimeError()),
    )
    assert resources.cleanup_registry(tmp_path)[1] is False


def test_process_registration_released_before_pid_can_be_reused(tmp_path, monkeypatch):
    monkeypatch.setenv("XS_ACCEPTANCE_REGISTRY", str(tmp_path))
    resources.register("process", "123")
    resources.unregister("process", "123")
    assert not list(tmp_path.iterdir())


def test_child_failure_does_not_publish_exception_or_log(tmp_path, capsys):
    with pytest.raises(ChildProcessError):
        runner.child(
            [
                sys.executable,
                "-c",
                "import sys;print('private cookie=canary');sys.exit(3)",
            ],
            dict(os.environ),
            5,
            tmp_path,
        )
    assert "canary" not in capsys.readouterr().out
    diagnostic = (tmp_path / "failure.json").read_text()
    assert "canary" not in diagnostic
    assert json.loads(diagnostic) == {"returncode": 3, "locations": []}


def test_timeout_terminates_process_group(tmp_path):
    with pytest.raises(TimeoutError):
        runner.child(
            [sys.executable, "-c", "import time;time.sleep(20)"],
            dict(os.environ),
            0.1,
            tmp_path,
        )


def test_private_atomic_report(tmp_path):
    path = tmp_path / "report.json"
    evidence.atomic_json(path, report())
    assert path.stat().st_mode & 0o777 == 0o600
    assert not path.with_suffix(".tmp").exists()


def test_identity_includes_untracked_inputs_excludes_evidence(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.test",
            "commit",
            "--allow-empty",
            "-qm",
            "fixture",
        ],
        check=True,
    )
    (tmp_path / "backend").mkdir()
    source = tmp_path / "backend/new.py"
    source.write_text("original")
    first = evidence.identity(tmp_path)
    source.write_text("changed")
    second = evidence.identity(tmp_path)
    assert first["sha256"] != second["sha256"]
    (tmp_path / "output").mkdir()
    (tmp_path / "output/report.json").write_text("generated")
    assert evidence.identity(tmp_path)["sha256"] == second["sha256"]


def test_064_cannot_become_dependency():
    backlog = json.loads(
        (manifest.ROOT / "docs/delivery/xSyncrAI-MVP1-Backlog.json").read_text()
    )
    value = copy.deepcopy(backlog)
    next(s for s in value["stories"] if s["id"] == "xSyncrAI-069")["depends_on"].append(
        "xSyncrAI-064"
    )
    with pytest.raises(ValueError):
        manifest.load(backlog=value)


def test_missing_prerequisite_is_actionable(monkeypatch, tmp_path):
    monkeypatch.setattr(runtime, "ROOT", tmp_path)
    with pytest.raises(RuntimeError, match="Set up backend/.venv"):
        runtime.preflight()


def test_inventory_does_not_start_services(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["acceptance", "--list"])
    monkeypatch.setattr(runner, "preflight", lambda: pytest.fail("Started services"))
    assert runner.main() == 0
    assert json.loads(capsys.readouterr().out)["mode"] == "inventory-only"


def test_invalid_stage_is_rejected_before_execution(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["acceptance", "--stage", "A99"])
    with pytest.raises(SystemExit) as error:
        runner.main()
    assert error.value.code == 2


def test_default_destination_preserves_standalone_location(tmp_path, monkeypatch):
    monkeypatch.delenv("XS_ACCEPTANCE_EVIDENCE", raising=False)
    assert evidence.evidence_path(tmp_path / "old") == tmp_path / "old"


def test_empty_assertions_cannot_pass():
    data = report()
    data["assertions"] = {}
    with pytest.raises(ValueError):
        runner.validate_report(data)


def test_python_probe_denies_external_before_dispatch(tmp_path):
    script = tmp_path / "probe.py"
    script.write_text(
        "import socket\nsocket.create_connection(('api.openai.com',443))\n"
    )
    result = subprocess.run(
        [sys.executable, "-m", "localdev.owner_acceptance.probe", "file", str(script)],
        cwd=manifest.ROOT,
        env=runtime.offline_environment(),
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode != 0
    assert "external network forbidden" in result.stderr
    # The raw socket boundary is independently fail-closed as well.
    from scripts.recovery_network import guarded_connect

    called = []
    with pytest.raises(AssertionError, match="external network forbidden"):
        guarded_connect(lambda *_: called.append(True), None, ("203.0.113.1", 443))
    assert not called


@pytest.mark.parametrize("number", [2, 15])
def test_real_signal_stops_child_and_releases_process_registration(tmp_path, number):
    code = """import importlib,os,signal,sys,threading
from pathlib import Path
from types import SimpleNamespace
m=importlib.import_module('localdev.owner_acceptance.__main__')
signal.signal(int(sys.argv[2]),m.interrupted)
threading.Timer(.5,lambda:os.kill(os.getpid(),int(sys.argv[2]))).start()
try:
 args=[sys.executable,'-c','import time;time.sleep(30)']
 m.child(args,dict(os.environ),10,Path(sys.argv[1]))
except m.Interrupted:
 print('released')
"""
    env = dict(os.environ, XS_ACCEPTANCE_REGISTRY=str(tmp_path))
    result = subprocess.run(
        [sys.executable, "-c", code, str(tmp_path), str(number)],
        env=env,
        cwd=manifest.ROOT,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert result.returncode == 0 and "released" in result.stdout
    assert not list(tmp_path.glob("*.json"))


def test_strict_project_cleanup_propagates_down_failure(monkeypatch):
    from scripts.verify_demo import Project

    value = Project.__new__(Project)
    value.name = "exclusively-owned"
    value.compose = lambda *args, **kwargs: SimpleNamespace(returncode=1)
    monkeypatch.setenv("XS_ACCEPTANCE_RUN", "xs069-test")
    with pytest.raises(RuntimeError, match="cleanup failed"):
        value.remove()


def test_deployment_metadata_retains_allowlisted_observations_only(tmp_path):
    path = tmp_path / "A05/deployment.json"
    path.parent.mkdir()
    path.write_text(
        json.dumps(
            {
                "migration_heads": {"app": ["app_test"]},
                "images": [
                    {
                        "ID": "image",
                        "Repository": "owned",
                        "Tag": "local",
                        "private": "secret",
                    }
                ],
                "secret": "do-not-copy",
            }
        )
    )
    (path.parent / "provider-audit.json").write_text('{"private":"secret"}')
    data = evidence.deployment_metadata(tmp_path)
    assert data[0]["migration_heads"] == {"app": ["app_test"]}
    assert data[0]["images"] == [{"ID": "image", "Repository": "owned", "Tag": "local"}]
    assert "secret" not in json.dumps(data)


def test_registration_failure_still_terminates_created_child(tmp_path, monkeypatch):
    original = subprocess.Popen
    created = []

    def start(*args, **kwargs):
        value = original(*args, **kwargs)
        created.append(value)
        return value

    monkeypatch.setattr(runner.subprocess, "Popen", start)

    def fail(*_):
        raise RuntimeError("registry unavailable")

    monkeypatch.setattr(runner, "register", fail)
    with pytest.raises(RuntimeError, match="registry unavailable"):
        runner.child(
            [sys.executable, "-c", "import time;time.sleep(30)"],
            dict(os.environ),
            10,
            tmp_path,
        )
    assert len(created) == 1 and created[0].poll() is not None


def test_cluster_fallback_selects_only_exact_ownership_label(monkeypatch):
    calls = []

    def call(*args, **kwargs):
        calls.append(args)
        if args[0] == "ps":
            return SimpleNamespace(stdout="full-container-id\n")
        if args[0] == "inspect":
            return SimpleNamespace(
                stdout=json.dumps(
                    [
                        {
                            "Id": "full-container-id",
                            "Config": {"Labels": {"org.xsyncrai.run": "owned-token"}},
                        }
                    ]
                )
            )
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(resources, "docker", call)
    resources.remove_cluster("owned-token")
    assert calls[0][-1] == "label=org.xsyncrai.run=owned-token"
    assert calls[-1] == ("rm", "-f", "full-container-id")


def test_required_carousel_assertion_cannot_be_silently_dropped():
    data = report()
    data["assertions"].pop("A07.carousel")
    with pytest.raises(ValueError, match="Incomplete run"):
        runner.validate_report(data)


def test_source_asset_bytes_are_part_of_build_identity(tmp_path):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.test",
            "commit",
            "--allow-empty",
            "-qm",
            "fixture",
        ],
        check=True,
    )
    asset = tmp_path / "frontend/src/assets/logo.png"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(b"original asset")
    before = evidence.identity(tmp_path)
    asset.write_bytes(b"changed asset")
    assert evidence.identity(tmp_path)["sha256"] != before["sha256"]


def test_existing_project_is_refused_before_registration(tmp_path, monkeypatch):
    from scripts.verify_demo import Project

    monkeypatch.setenv("XS_ACCEPTANCE_REGISTRY", str(tmp_path))
    monkeypatch.setattr(
        resources,
        "project_inventory",
        lambda _: {"containers": ["unrelated"], "volumes": [], "networks": []},
    )
    monkeypatch.setattr(
        resources, "register", lambda *_: pytest.fail("Registered pre-existing target")
    )
    with pytest.raises(RuntimeError, match="refuses an existing"):
        Project("collision", "same-run-id", tmp_path)
    assert not list(tmp_path.iterdir())


def test_independent_evaluator_host_file_changes_do_not_invalidate_runtime_identity(
    tmp_path,
):
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(tmp_path),
            "-c",
            "user.name=Test",
            "-c",
            "user.email=test@example.test",
            "commit",
            "--allow-empty",
            "-qm",
            "fixture",
        ],
        check=True,
    )
    tool = tmp_path / "scripts/verify_evaluator_initial.py"
    tool.parent.mkdir()
    tool.write_text("independent tooling")
    before = evidence.identity(tmp_path)
    tool.write_text("continued independent work")
    assert evidence.identity(tmp_path)["sha256"] == before["sha256"]
    source = tmp_path / "backend/src/published_runtime.py"
    source.parent.mkdir(parents=True)
    source.write_text("runtime change")
    assert evidence.identity(tmp_path)["sha256"] != before["sha256"]


def test_dirty_metadata_change_without_build_input_drift_does_not_block_064():
    data = report()
    data["source_after"]["dirty"] = False
    runner.validate_report(data)


def test_cleanup_removes_containers_before_image_even_if_registry_names_sort_otherwise(
    tmp_path, monkeypatch
):
    evidence.atomic_json(tmp_path / "a.json", {"kind": "image", "value": "owned-image"})
    evidence.atomic_json(tmp_path / "b.json", {"kind": "container", "value": "full-id"})
    removed = []

    def call(*args, **kwargs):
        if args[0] == "ps":
            return SimpleNamespace(
                stdout="full-id\n" if args[-1] == "id=full-id" else ""
            )
        if args[:2] == ("image", "inspect"):
            return SimpleNamespace(
                returncode=0,
                stdout=json.dumps(
                    [{"Config": {"Labels": {"org.xsyncrai.acceptance": "owned-image"}}}]
                ),
            )
        removed.append(args)
        return SimpleNamespace(stdout="")

    monkeypatch.setattr(resources, "docker", call)
    assert resources.cleanup_registry(tmp_path)[1] is True
    assert removed == [("rm", "-f", "full-id"), ("image", "rm", "owned-image")]


def test_stage_private_credentials_removed_without_deleting_evidence(tmp_path):
    private = tmp_path / "A01/private-tmp"
    private.mkdir(parents=True)
    (private / "credentials.json").write_text("synthetic-canary")
    retained = private.parent / "review.json"
    retained.write_text("retained")
    assert resources.cleanup_private_files(tmp_path) == "removed"
    assert not private.exists() and retained.read_text() == "retained"


def test_private_credential_cleanup_failure_is_not_success(tmp_path, monkeypatch):
    import shutil

    (tmp_path / "A01/private-tmp").mkdir(parents=True)

    def fail(_):
        raise OSError("denied")

    monkeypatch.setattr(shutil, "rmtree", fail)
    assert resources.cleanup_private_files(tmp_path) == "failed"


def test_short_private_workspace_removed_without_touching_capture_root(tmp_path):
    workspace = tmp_path / "short-private"
    workspace.mkdir()
    (workspace / "secret").write_text("canary")
    captures = tmp_path / "evidence"
    captures.mkdir()
    (captures / "capture.json").write_text("retained")
    assert resources.cleanup_private_files(captures, workspace) == "removed"
    assert (
        not workspace.exists() and (captures / "capture.json").read_text() == "retained"
    )


@pytest.mark.parametrize(
    "body,expected", [("assert True", 0), ("pytest.skip('required assertion')", 1)]
)
def test_acceptance_pytest_rejects_skips(tmp_path, body, expected):
    test = tmp_path / "test_required.py"
    test.write_text("import pytest\ndef test_required():\n    " + body + "\n")
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "localdev.owner_acceptance.probe",
            "module",
            "pytest",
            "-c",
            "/dev/null",
            "-q",
            str(test),
        ],
        cwd=manifest.ROOT,
        capture_output=True,
        text=True,
        timeout=30,
        env=dict(os.environ, PYTEST_DISABLE_PLUGIN_AUTOLOAD="1"),
    )
    assert result.returncode == expected


def test_stale_or_missing_frontend_build_is_rejected(tmp_path):
    with pytest.raises(ValueError, match="missing"):
        evidence.frontend_build_identity(tmp_path)
    (tmp_path / "index.html").write_text("current")
    (tmp_path / "bundle.js").write_text("current source bundle")
    current = evidence.frontend_build_identity(tmp_path)
    evidence.require_frontend_build(current, tmp_path)
    (tmp_path / "bundle.js").write_text("stale source bundle")
    with pytest.raises(ValueError, match="changed"):
        evidence.require_frontend_build(current, tmp_path)


def test_redirected_evidence_preserves_prior_story_files(tmp_path, monkeypatch):
    monkeypatch.setattr(evidence, "ROOT", tmp_path)
    old = tmp_path / "tasks/evidence/xSyncrAI-071/offline"
    old.mkdir(parents=True)
    (old / "previous.json").write_text("retained")
    monkeypatch.setenv(
        "XS_ACCEPTANCE_EVIDENCE", str(tmp_path / "output/owner-acceptance/new/A06")
    )
    target = evidence.evidence_path(old)
    (target / "previous.json").write_text("current")
    assert (old / "previous.json").read_text() == "retained"
    assert target != old


def test_retained_demo_snapshot_detects_credentials_and_output_changes(tmp_path):
    from scripts.verify_demo import retained_demo_identity

    absent = retained_demo_identity(tmp_path)
    private = tmp_path / ".env.compose-demo"
    private.mkdir()
    secret = private / "private.json"
    secret.write_text("disposable original")
    original = retained_demo_identity(tmp_path)
    assert original != absent
    assert retained_demo_identity(tmp_path) == original
    secret.write_text("changed")
    assert retained_demo_identity(tmp_path) != original
    secret.write_text("disposable original")
    assert retained_demo_identity(tmp_path) == original
    output = tmp_path / "output/demo"
    output.mkdir(parents=True)
    (output / "result.json").write_text("new output")
    assert retained_demo_identity(tmp_path) != original
