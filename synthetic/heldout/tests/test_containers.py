"""Docker probe of the running service containers (design D7); a completion gate.

Bounded evidence: today's images and Compose definitions cannot see a canary placed in a private
root, nor any held-out variable. It does not prove future prompt-time isolation. Run explicitly:
    synthetic/.venv/bin/python -m pytest synthetic/heldout/tests -m containers
Without Docker this test fails (gate unverified); it is never skipped or mocked to pass.
"""

import json
import os
import secrets
import subprocess

import pytest

from synthetic.heldout.tests.conftest import REPO

pytestmark = pytest.mark.containers
SERVICES = ("api", "workflow")
SEARCH = "/app /data /run /tmp /home /root /etc /srv /opt /mnt /var /usr/local"
SCRIPT = (
    'test -e "$1" && echo FOUND_PATH; '
    "env | grep -q XSYNCRAI_HELDOUT && echo FOUND_ENV; "
    f'grep -rlsF "$2" {SEARCH} 2>/dev/null | head -1 | sed "s/^/FOUND_TOKEN /"; '
    "echo PROBE_DONE"
)


@pytest.fixture(scope="module")
def probe(tmp_path_factory):
    if subprocess.run(["docker", "info"], capture_output=True).returncode != 0:
        pytest.fail("Docker is unavailable: the container gate remains unverified")
    base = tmp_path_factory.mktemp("probe")
    root = base / "private"
    root.mkdir(mode=0o700)
    token = "canary-" + secrets.token_hex(16)
    (root / "canary.txt").write_text(token)
    config = base / "config"
    config.mkdir(mode=0o700)
    # Compose validates all secret mounts even when a probe overrides entrypoint.
    # These are disposable placeholders, not usable runtime credentials.
    for name in ("api-auth.json", "api-app.json", "runtime-sync.json", "runtime-workflow.json"):
        (config / name).write_text("{}")
    for name in ("postgres-password", "workflow-service-secret"):
        (config / name).write_text("disposable")
    project = "xs019probe" + secrets.token_hex(4)
    from localdev.owner_acceptance.resources import register

    register("compose", project)
    env = dict(
        os.environ, SYNCRAI_CONFIG_DIR=str(config), XSYNCRAI_HELDOUT_ROOT=str(root), COMPOSE_PROJECT_NAME=project
    )
    compose = ["docker", "compose", "-f", str(REPO / "compose.yaml")]
    built = subprocess.run([*compose, "build", *SERVICES], cwd=REPO, env=env, capture_output=True, text=True)
    assert built.returncode == 0, built.stderr[-2000:]
    yield {"root": root, "token": token, "env": env, "compose": compose}
    subprocess.run(
        [*compose, "down", "-v", "--remove-orphans", "--rmi", "local"],
        cwd=REPO,
        env=env,
        capture_output=True,
        check=bool(os.environ.get("XS_ACCEPTANCE_RUN")),
        timeout=120,
    )


def _run(probe, service, extra=()):
    result = subprocess.run(
        [
            *probe["compose"],
            "run",
            "--rm",
            "--no-deps",
            "-T",
            *extra,
            "--entrypoint",
            "sh",
            service,
            "-c",
            SCRIPT,
            "sh",
            str(probe["root"]),
            probe["token"],
        ],
        cwd=REPO,
        env=probe["env"],
        capture_output=True,
        text=True,
        timeout=600,
    )
    assert "PROBE_DONE" in result.stdout, result.stderr[-2000:]
    return result.stdout


def test_compose_config_carries_no_held_out_mount_or_variable(probe):
    rendered = subprocess.run(
        [*probe["compose"], "config", "--format", "json"],
        cwd=REPO,
        env=probe["env"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    config = json.loads(rendered)
    root = str(probe["root"])
    for name, service in config["services"].items():
        for volume in service.get("volumes", []):
            assert not str(volume.get("source", "")).startswith(root), name
        environment = json.dumps(service.get("environment", {}))
        assert root not in environment and "XSYNCRAI_HELDOUT" not in environment, name


@pytest.mark.parametrize("service", SERVICES)
def test_service_container_cannot_see_private_root(probe, service):
    output = _run(probe, service)
    assert "FOUND" not in output, output


def test_control_mount_is_detected(probe):
    output = _run(probe, "api", ["-v", f"{probe['root']}:/data/control:ro"])
    assert "FOUND_TOKEN" in output, output


@pytest.mark.parametrize("service", SERVICES)
def test_runtime_images_exclude_host_evaluator_verifiers(probe, service):
    script = """from pathlib import Path
names = {'verify_evaluator_environment.py','verify_evaluator_initial.py','verify_evaluator_explanation.py'}
found = [p.name for root in ('/app','/workspace') for p in Path(root).rglob('*.py') if p.name in names]
assert not found, found
print('HOST_VERIFIERS_ABSENT')
"""
    result = subprocess.run(
        [*probe["compose"], "run", "--rm", "--no-deps", "-T", "--entrypoint", "python", service, "-c", script],
        cwd=REPO,
        env=probe["env"],
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0 and "HOST_VERIFIERS_ABSENT" in result.stdout
