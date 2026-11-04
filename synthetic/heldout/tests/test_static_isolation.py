"""Static, bounded evidence: Compose mounts, Dockerfiles and service source (design D7).

This covers today's Compose file, Dockerfiles and service source only; it does not prove
prompt-time isolation for models that do not exist yet (043/049).
"""

import re

from synthetic.heldout.tests.conftest import REPO

ALLOWED_BIND = "${SYNCRAI_CONFIG_DIR:-./.env.compose}"
SERVICE_SOURCES = [
    "backend/src",
    "agentic-workflow/src",
    "frontend/src",
    "localdev",
    "compose.yaml",
    "backend/Dockerfile",
    "agentic-workflow/Dockerfile",
    "frontend/Dockerfile",
]
FORBIDDEN = [
    "XSYNCRAI_HELDOUT",
    ".xsyncrai/private",
    "synthetic.heldout",
    "synthetic/heldout",
    "runtime-inputs",
    "sealed-ids",
]


def mount_problems(compose_text):
    problems = []
    for source in re.findall(r"source: (\S+)", compose_text):
        if source != ALLOWED_BIND:
            problems.append(f"bind source {source!r}")
    for source in re.findall(r"^\s+- ([^\s:]+):/", compose_text, re.M):
        if source.startswith((".", "/", "~", "$")):
            problems.append(f"short-syntax bind {source!r}")
    return problems


def reference_problems(paths):
    problems = []
    for base in paths:
        target = REPO / base
        files = (
            [target]
            if target.is_file()
            else [
                p for p in target.rglob("*") if p.is_file() and "node_modules" not in p.parts and ".venv" not in p.parts
            ]
        )
        for path in files:
            if path.suffix in (".png", ".ico", ".woff", ".woff2", ".pdf"):
                continue
            text = path.read_text(errors="ignore")
            problems += [f"{path.relative_to(REPO)}: {word}" for word in FORBIDDEN if word in text]
    return problems


def test_compose_mounts_are_named_volumes_or_the_config_dir():
    assert mount_problems((REPO / "compose.yaml").read_text()) == []


def test_planted_bind_mount_is_detected():
    planted = "    volumes:\n      - type: bind\n        source: /srv/example/.xsyncrai/private\n      - ../x:/y\n"
    assert len(mount_problems(planted)) == 2


def test_dockerfiles_copy_no_generator_output_or_private_material():
    for dockerfile in ("backend/Dockerfile", "agentic-workflow/Dockerfile", "frontend/Dockerfile"):
        for line in (REPO / dockerfile).read_text().splitlines():
            if line.startswith(("COPY", "ADD")):
                assert not any(word in line for word in ("synthetic", "output", "heldout", ".xsyncrai")), line


def test_service_sources_name_no_held_out_location():
    assert reference_problems(SERVICE_SOURCES) == []


def test_planted_service_reference_is_detected(tmp_path, monkeypatch):
    planted = REPO / "localdev" / "_planted_probe.py"
    planted.write_text('ROOT = "XSYNCRAI_HELDOUT"\n')
    try:
        assert reference_problems(["localdev"]) == ["localdev/_planted_probe.py: XSYNCRAI_HELDOUT"]
    finally:
        planted.unlink()
