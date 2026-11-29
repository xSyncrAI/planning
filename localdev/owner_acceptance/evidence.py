"""Private acceptance output locations and immutable source identity."""

import hashlib
import json
import os
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
# These independent 064 host tools are not runtime build or 069 runner inputs.
EVALUATOR_ONLY = {
    "scripts/evaluation_child.py",
    "scripts/evaluation_explanation_probe.py",
    "scripts/evaluation_worker.py",
    "scripts/verify_evaluator_environment.py",
    "scripts/verify_evaluator_explanation.py",
    "scripts/verify_evaluator_initial.py",
    "backend/tests/test_evaluator_client.py",
    "backend/tests/test_evaluator_export.py",
    "frontend/acceptance/evaluator-report.mjs",
}


def evidence_path(default):
    """Optional harness destination; standalone story paths remain unchanged."""
    base = os.environ.get("XS_ACCEPTANCE_EVIDENCE")
    if base:
        candidate = Path(base).resolve()
        allowed = (ROOT / "output/owner-acceptance").resolve()
        if not candidate.is_relative_to(allowed) or candidate == allowed:
            raise ValueError(
                "Acceptance evidence must be in an exclusive run directory"
            )
        # A stage may run several old story runners. Preserve their hierarchy.
        relative = Path(default).relative_to(ROOT)
        candidate = candidate / relative
    else:
        candidate = Path(default)
    candidate.mkdir(parents=True, exist_ok=True)
    return candidate


def identity(root=ROOT):
    """Hash actual checkout build inputs, including untracked source, not outputs."""
    files = (
        subprocess.check_output(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
            cwd=root,
        )
        .decode()
        .split("\0")
    )
    digest = hashlib.sha256()
    count = 0
    for name in sorted(set(files)):
        path = root / name
        if not path.is_file() or name in EVALUATOR_ONLY:
            continue
        if name.startswith(
            ("output/", "tasks/", "openspec/", "docs/", "presentations/")
        ):
            continue
        if (
            not name.startswith(
                (
                    "backend/",
                    "frontend/",
                    "agentic-workflow/",
                    "database/",
                    "localdev/",
                    "scripts/",
                    "synthetic/",
                    "mocks/",
                )
            )
            and name != "compose.yaml"
        ):
            continue
        # Exclude private datasets, ignored files, caches and generated captures.
        if any(
            part in {"__pycache__", "node_modules", ".venv", "dist"}
            for part in path.parts
        ):
            continue
        if name.startswith("synthetic/evaluation/") or path.suffix == ".pyc":
            continue
        digest.update(name.encode() + b"\0" + path.read_bytes())
        count += 1
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=root))
    return {
        "revision": revision,
        "dirty": dirty,
        "sha256": digest.hexdigest(),
        "files": count,
    }


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n")
    temporary.chmod(0o600)
    temporary.replace(path)


def deployment_metadata(folder):
    """Collect only allowlisted non-secret image/migration observations."""
    records = []
    for path in sorted(folder.rglob("*.json")):
        if path.name != "deployment.json" and not path.name.startswith(
            "xsyncrai-smoke-"
        ):
            continue
        data = json.loads(path.read_text())
        heads = data.get("migration_heads", {})
        images = [
            {
                key: row[key]
                for key in ("ID", "Repository", "Tag", "Platform")
                if key in row
            }
            for row in data.get("images", [])
        ]
        if heads or images:
            records.append(
                {
                    "artifact": str(path.relative_to(folder)),
                    "migration_heads": heads,
                    "images": images,
                    "input_documents": [
                        {key: item[key] for key in ("id", "sha256", "bytes")}
                        for item in data.get("input_documents", [])
                    ],
                }
            )
    return records


def same_source(before, after):
    """Git dirty state is recorded, while exact build input identity gates success."""
    return after is not None and all(
        before[key] == after[key] for key in ("revision", "sha256", "files")
    )


def frontend_build_identity(dist=None):
    """Fingerprint a complete built frontend; reject missing/stale output."""
    dist = Path(dist) if dist is not None else ROOT / "frontend/dist"
    if not (dist / "index.html").is_file():
        raise ValueError("Frontend build is missing")
    digest = hashlib.sha256()
    for asset in sorted(dist.rglob("*")):
        if asset.is_file():
            digest.update(str(asset.relative_to(dist)).encode())
            digest.update(asset.read_bytes())
    return digest.hexdigest()


def require_frontend_build(expected, dist=None):
    if frontend_build_identity(dist) != expected:
        raise ValueError("Frontend build changed during acceptance")
