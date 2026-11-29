"""Shared prerequisite and offline environment policy."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

from localdev.owner_acceptance.manifest import ROOT


def offline_environment(source=None):
    source = os.environ if source is None else source
    env = {
        k: v
        for k, v in source.items()
        if not (
            k.startswith(
                (
                    "OPENAI_",
                    "ANTHROPIC_",
                    "AWS_",
                    "SYNCRAI_",
                    "XS_",
                    "XSYNCRAI_",
                    "LANGCHAIN_",
                    "LANGSMITH_",
                    "OTEL_",
                )
            )
            or k
            in {
                "COMPOSE_FILE",
                "COMPOSE_PROJECT_NAME",
                "DATABASE_URL",
                "PGPASSWORD",
                "NODE_OPTIONS",
            }
        )
    }
    env.update(PYTHONPATH=str(ROOT) + ":" + str(ROOT / "backend"), PYTHONUNBUFFERED="1")
    return env


def node_executable():
    candidates = [
        shutil.which("node"),
        "/opt/homebrew/opt/node@24/bin/node",
        "/usr/local/opt/node@24/bin/node",
    ]
    for candidate in candidates:
        if not candidate or not Path(candidate).is_file():
            continue
        result = subprocess.run(
            [candidate, "-p", "process.versions.node"],
            capture_output=True,
            text=True,
            timeout=10,
        )
        if result.returncode == 0:
            version = tuple(map(int, result.stdout.strip().split(".")))
            if (24, 19, 0) <= version < (25, 0, 0):
                return candidate
    raise RuntimeError("Install supported Node 24 following frontend/README.md")


def preflight():
    for name in ("backend", "agentic-workflow", "synthetic"):
        python = ROOT / name / ".venv/bin/python"
        if not python.is_file():
            raise RuntimeError("Set up " + name + "/.venv first")
        version = subprocess.check_output(
            [
                str(python),
                "-c",
                "import sys;print('.'.join(map(str,sys.version_info[:2])))",
            ],
            text=True,
            timeout=10,
        ).strip()
        if version != "3.13":
            raise RuntimeError("Python 3.13 required for " + name)
    node = node_executable()
    if not shutil.which("docker"):
        raise RuntimeError("Install Docker/Compose first")
    for command in (
        ["docker", "info", "--format", "{{.OSType}}"],
        ["docker", "compose", "version"],
    ):
        subprocess.run(command, check=True, capture_output=True, timeout=30)
    browser = subprocess.run(
        [
            node,
            "--input-type=module",
            "-e",
            "import {chromium} from '@playwright/test';"
            "import {existsSync} from 'node:fs';"
            "process.exit(existsSync(chromium.executablePath())?0:1)",
        ],
        cwd=ROOT / "frontend",
        capture_output=True,
        timeout=15,
    )
    if browser.returncode:
        raise RuntimeError(
            "Install locked frontend dependencies and pinned Playwright Chromium first"
        )
    if shutil.disk_usage(ROOT).free < 4 * 1024**3:
        raise RuntimeError("At least 4 GiB host disk headroom required")
    return {
        "node": subprocess.check_output([node, "--version"], text=True).strip(),
        "provider_mode": "offline",
        "paid_calls": 0,
        "python": sys.version.split()[0],
        "docker": subprocess.check_output(
            ["docker", "version", "--format", "{{.Server.Version}}"],
            text=True,
            timeout=30,
        ).strip(),
        "compose": subprocess.check_output(
            ["docker", "compose", "version", "--short"], text=True, timeout=30
        ).strip(),
    }
