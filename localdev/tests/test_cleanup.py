"""Deletion boundaries for legacy disposable credential cleanup."""

import os
import shutil
import subprocess
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts/compose-cleanup.sh"


def fixture(tmp_path):
    scripts = tmp_path / "scripts"
    scripts.mkdir()
    copied = scripts / SCRIPT.name
    shutil.copy2(SCRIPT, copied)
    docker = tmp_path / "bin/docker"
    docker.parent.mkdir()
    docker.write_text("""#!/bin/sh
[ "${MOCK_FAIL:-0}" = 0 ] || exit 1
case "$1" in
 ps) printf '%s\\n' test-container ;;
 volume) printf '%s\\n' "${MOCK_VOLUMES:-}" ;;
 inspect) printf '%s\\n' "${MOCK_MOUNT:-}" ;;
 *) exit 2 ;;
esac
""")
    docker.chmod(0o755)
    env = dict(os.environ, PATH=str(docker.parent) + os.pathsep + os.environ["PATH"])
    env.pop("SYNCRAI_CONFIG_DIR", None)
    return copied, env


def profile(root, name):
    folder = root / name
    folder.mkdir()
    (folder / "verification").write_text("disposable")
    (folder / ".env.database-compose.json").write_text("test credential sentinel")
    return folder


def run(script, env):
    subprocess.run(["sh", str(script)], env=env, check=True, capture_output=True)


def test_removes_only_recognized_disposable_profile(tmp_path):
    script, env = fixture(tmp_path)
    obsolete = profile(tmp_path, ".env.compose-check.obsolete")
    persistent = profile(tmp_path, ".env.compose")
    unknown = profile(tmp_path, ".env.compose-check.unknown")
    (unknown / "personal-notes").write_text("preserve")
    linked = tmp_path / ".env.compose-check.link"
    linked.symlink_to(persistent, target_is_directory=True)
    run(script, env)
    assert not obsolete.exists()
    assert persistent.exists() and unknown.exists() and linked.is_symlink()


def test_preserves_mounted_profile_even_for_stopped_container(tmp_path):
    script, env = fixture(tmp_path)
    mounted = profile(tmp_path, ".env.compose-check.mounted")
    env["MOCK_MOUNT"] = str(mounted / "postgres-password")
    run(script, env)
    assert mounted.exists()


def test_preserves_selected_configuration(tmp_path):
    script, env = fixture(tmp_path)
    selected = profile(tmp_path, ".env.compose-check.selected")
    env["SYNCRAI_CONFIG_DIR"] = str(selected)
    run(script, env)
    assert selected.exists()


def test_preserves_profiles_when_verification_volumes_remain(tmp_path):
    script, env = fixture(tmp_path)
    retained = profile(tmp_path, ".env.compose-check.retained")
    env["MOCK_VOLUMES"] = "xsyncrai-check-123_postgres_data"
    run(script, env)
    assert retained.exists()


def test_preserves_profiles_when_docker_inventory_fails(tmp_path):
    script, env = fixture(tmp_path)
    retained = profile(tmp_path, ".env.compose-check.retained")
    env["MOCK_FAIL"] = "1"
    run(script, env)
    assert retained.exists()
