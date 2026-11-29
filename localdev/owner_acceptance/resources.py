"""Exact ownership registration shared by child harnesses and the supervisor."""

import json
import os
import signal
import subprocess
import time
from pathlib import Path

from localdev.owner_acceptance.evidence import atomic_json


def docker(*args, check=True):
    return subprocess.run(
        ["docker", *args], check=check, capture_output=True, text=True, timeout=90
    )


def register(kind, value):
    folder = os.environ.get("XS_ACCEPTANCE_REGISTRY")
    if folder:
        if kind not in {"compose", "container", "process", "image", "cluster"}:
            raise ValueError("Unknown owned resource")
        import hashlib

        key = hashlib.sha256((kind + value).encode()).hexdigest()
        if kind == "compose" and any(project_inventory(value).values()):
            raise ValueError("Refusing pre-existing Compose ownership")
        if (
            kind == "cluster"
            and docker(
                "ps", "-aq", "--filter", "label=org.xsyncrai.run=" + value
            ).stdout.strip()
        ):
            raise ValueError("Refusing pre-existing cluster ownership")
        if (
            kind == "image"
            and docker("image", "inspect", value, check=False).returncode == 0
        ):
            raise ValueError("Refusing pre-existing image ownership")
        atomic_json(Path(folder) / (key + ".json"), {"kind": kind, "value": value})


def project_inventory(name):
    return {
        "containers": docker(
            "ps", "-aq", "--filter", "label=com.docker.compose.project=" + name
        ).stdout.split(),
        "volumes": docker(
            "volume", "ls", "-q", "--filter", "label=com.docker.compose.project=" + name
        ).stdout.split(),
        "networks": docker(
            "network",
            "ls",
            "-q",
            "--filter",
            "label=com.docker.compose.project=" + name,
        ).stdout.split(),
    }


def assert_project_removed(name):
    if any(project_inventory(name).values()):
        raise RuntimeError("Owned Compose resources remain")


def cleanup_registry(folder):
    """Fallback after a child was interrupted; validate exact recorded ownership."""
    results = []
    failed = False
    entries = [json.loads(path.read_text()) for path in Path(folder).glob("*.json")]
    priorities = {"process": 0, "compose": 1, "cluster": 2, "container": 2, "image": 3}
    for row in sorted(entries, key=lambda value: priorities.get(value["kind"], 99)):
        kind, value = row["kind"], row["value"]
        try:
            if kind == "compose":
                inventory = project_inventory(value)
                # Each object was selected by an exact daemon-side project label.
                if inventory["containers"]:
                    docker("rm", "-f", *inventory["containers"])
                if inventory["volumes"]:
                    docker("volume", "rm", *inventory["volumes"])
                if inventory["networks"]:
                    docker("network", "rm", *inventory["networks"])
                assert_project_removed(value)
            elif kind == "container":
                found = docker(
                    "ps", "-aq", "--no-trunc", "--filter", "id=" + value
                ).stdout.split()
                if found:
                    if found != [value]:
                        raise ValueError("Container identity mismatch")
                    docker("rm", "-f", value)
            elif kind == "cluster":
                remove_cluster(value)
            elif kind == "image":
                result = docker("image", "inspect", value, check=False)
                if result.returncode == 0:
                    info = json.loads(result.stdout)[0]
                    if (
                        info["Config"].get("Labels", {}).get("org.xsyncrai.acceptance")
                        != value
                    ):
                        raise ValueError("Image ownership mismatch")
                    # A planned label also covers interruption before create
                    # returns the container ID to the child harness.
                    owned = docker(
                        "ps",
                        "-aq",
                        "--no-trunc",
                        "--filter",
                        "label=org.xsyncrai.acceptance=" + value,
                    ).stdout.split()
                    for identity in owned:
                        container = json.loads(docker("inspect", identity).stdout)[0]
                        if (
                            container["Config"]["Labels"].get("org.xsyncrai.acceptance")
                            != value
                        ):
                            raise ValueError("Linux container ownership mismatch")
                        docker("rm", "-f", identity)
                    docker("image", "rm", value)
            elif kind == "process":
                pid = int(value)
                try:
                    os.killpg(pid, signal.SIGTERM)
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        try:
                            os.killpg(pid, 0)
                        except ProcessLookupError:
                            break
                        time.sleep(0.1)
                    else:
                        os.killpg(pid, signal.SIGKILL)
                        deadline = time.monotonic() + 5
                        while time.monotonic() < deadline:
                            try:
                                os.killpg(pid, 0)
                            except ProcessLookupError:
                                break
                            time.sleep(0.1)
                        else:
                            raise RuntimeError("Owned process group remains")
                except ProcessLookupError:
                    pass
            else:
                raise ValueError("Unknown registry kind")
            results.append({"kind": kind, "status": "passed"})
        except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
            failed = True
            results.append({"kind": kind, "status": "failed"})
    return results, not failed


def unregister(kind, value):
    folder = os.environ.get("XS_ACCEPTANCE_REGISTRY")
    if folder:
        import hashlib

        key = hashlib.sha256((kind + value).encode()).hexdigest()
        (Path(folder) / (key + ".json")).unlink(missing_ok=True)


def remove_cluster(token):
    """Remove only the exact freshly generated database ownership label."""
    ids = docker(
        "ps", "-aq", "--no-trunc", "--filter", "label=org.xsyncrai.run=" + token
    ).stdout.split()
    for identity in ids:
        info = json.loads(docker("inspect", identity).stdout)[0]
        if (
            info["Id"] != identity
            or info["Config"]["Labels"].get("org.xsyncrai.run") != token
        ):
            raise ValueError("Cluster ownership mismatch")
        docker("rm", "-f", identity)


def cleanup_private_files(folder, private_base=None):
    """Remove only supervisor-created stage credential/session workspaces."""
    import shutil

    from localdev.owner_acceptance.manifest import STAGES

    if private_base is not None:
        try:
            shutil.rmtree(private_base)
            return "removed"
        except OSError:
            return "failed"
    found = False
    failed = False
    for stage in STAGES[:-1]:
        path = Path(folder) / stage / "private-tmp"
        if path.exists() or path.is_symlink():
            found = True
            try:
                shutil.rmtree(path)
            except OSError:
                failed = True
    return "failed" if failed else "removed" if found else "not-created"
