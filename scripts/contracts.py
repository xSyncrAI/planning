#!/usr/bin/env python3
"""Explicit immutable publication and read-only aggregate checks."""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
RELEASES = BACKEND / "contracts/releases"
sys.path.insert(0, str(BACKEND))
from src.contracts.check import canonical, check_release  # noqa: E402
from src.contracts.compatibility import compare, enforce_version, version_tuple  # noqa: E402


def exported(folder):
    output = subprocess.check_output(
        [str(ROOT / folder / ".venv/bin/python"), "-m", "src.contracts.export"],
        cwd=ROOT / folder,
    )
    return json.loads(output)


def generated(version):
    # Foundation models stay in the backend interpreter.
    from src.contracts.foundation import export_foundation

    foundation = export_foundation()
    foundation["info"]["version"] = version
    return {
        "application.openapi.json": exported("backend"),
        "workflow.openapi.json": exported("agentic-workflow"),
        "business-foundation.openapi.json": foundation,
    }


def sync_consumers(version):
    source = RELEASES / version
    manifest = json.loads((source / "manifest.json").read_text())
    for folder in ("agentic-workflow", "frontend"):
        names = set(manifest["artifacts"])
        if folder == "frontend":
            names.remove("workflow.openapi.json")
        target = ROOT / folder / "contracts/releases" / version
        target.mkdir(parents=True, exist_ok=True)
        subset = {
            **manifest,
            "artifacts": {n: manifest["artifacts"][n] for n in sorted(names)},
            "source_manifest_sha256": hashlib.sha256(
                (source / "manifest.json").read_bytes()
            ).hexdigest(),
        }
        for name in names:
            (target / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target / name)
        if manifest.get("migration_plan_sha256"):
            # The subset keeps the plan digest, so the plan itself must travel too.
            shutil.copyfile(source / "migration-plan.md", target / "migration-plan.md")
        (target / "manifest.json").write_bytes(canonical(subset))
        (ROOT / folder / "contracts/CURRENT").write_text(version + "\n")


def publish(version, migration_plan):
    version_tuple(version)
    target = RELEASES / version
    if target.exists():
        raise ValueError("Release already exists; snapshots are immutable")
    docs = generated(version)
    previous = (
        sorted(
            (
                p.name
                for p in RELEASES.iterdir()
                if p.is_dir() and not p.name.startswith(".")
            ),
            key=version_tuple,
        )
        if RELEASES.exists()
        else []
    )
    if previous:
        baseline = RELEASES / previous[-1]
        results = [
            compare(json.loads((baseline / n).read_text()), value)
            for n, value in docs.items()
        ]
        enforce_version(
            previous[-1],
            version,
            results,
            bool(migration_plan and Path(migration_plan).read_text().strip()),
        )
    RELEASES.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(prefix=".candidate-", dir=RELEASES) as temp:
        stage = Path(temp) / version
        stage.mkdir()
        records = {}
        for name, value in docs.items():
            (stage / name).write_bytes(canonical(value))
        shutil.copytree(BACKEND / "contracts/examples", stage / "examples")
        for path in sorted(stage.rglob("*.json")):
            name = path.relative_to(stage).as_posix()
            records[name] = {
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "owner": "workflow-api"
                if name == "workflow.openapi.json"
                else "application-api",
                "status": "implemented"
                if name in ("application.openapi.json", "workflow.openapi.json")
                else "planned",
            }
        manifest = {
            "version": version,
            "state": "candidate",
            "previous": previous[-1] if previous else None,
            "artifacts": records,
        }
        if migration_plan:
            # Preserve the migration plan itself, not just a mutable file path.
            (stage / "migration-plan.md").write_text(Path(migration_plan).read_text())
            manifest["migration_plan_sha256"] = hashlib.sha256(
                (stage / "migration-plan.md").read_bytes()
            ).hexdigest()
        (stage / "manifest.json").write_bytes(canonical(manifest))
        check_release(stage)
        stage.rename(target)
    (BACKEND / "contracts/CURRENT").write_text(version + "\n")
    sync_consumers(version)
    print("Published immutable candidate " + version + "; review is still required")


def check():
    version = (BACKEND / "contracts/CURRENT").read_text().strip()
    source = RELEASES / version
    manifest = check_release(source)
    for name, value in generated(version).items():
        if (source / name).read_bytes() != canonical(value):
            raise ValueError("Generated contract drift: " + name)
    for folder in ("agentic-workflow", "frontend"):
        target = ROOT / folder / "contracts/releases" / version
        if (ROOT / folder / "contracts/CURRENT").read_text().strip() != version:
            raise ValueError("Consumer version drift: " + folder)
        subset = check_release(target, require_workflow=folder != "frontend")
        expected = set(manifest["artifacts"])
        if folder == "frontend":
            expected.remove("workflow.openapi.json")
        if set(subset["artifacts"]) != expected:
            raise ValueError("Incomplete consumer subset: " + folder)
        if (
            subset.get("source_manifest_sha256")
            != hashlib.sha256((source / "manifest.json").read_bytes()).hexdigest()
        ):
            raise ValueError("Consumer manifest provenance drift: " + folder)
        for name in subset["artifacts"]:
            if (
                subset["artifacts"][name] != manifest["artifacts"][name]
                or (source / name).read_bytes() != (target / name).read_bytes()
            ):
                raise ValueError("Consumer artifact drift: " + folder + "/" + name)
    # These schemas are deliberately planned-only until the PDF runtime lands.
    # Independent service exporters and frozen digests still gate wire drift.
    candidates = []
    for folder in ("backend", "agentic-workflow"):
        candidates.append(
            subprocess.check_output(
                [
                    str(ROOT / folder / ".venv/bin/python"),
                    "-c",
                    (
                        "from src.contracts.pdf_candidate import check, export;"
                        "from src.contracts.business_transport import canonical;"
                        "check();print(canonical(export()))"
                    ),
                ],
                cwd=ROOT / folder,
            )
        )
    if candidates[0] != candidates[1]:
        raise ValueError("Independent PDF candidate schemas disagree")
    print(
        "PASS aggregate contracts: independent exporters, releases "
        "and consumer provenance"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=["check", "publish", "sync-consumers"])
    parser.add_argument("--version", default="1.0.0")
    parser.add_argument("--migration-plan")
    args = parser.parse_args()
    if args.operation == "publish":
        publish(args.version, args.migration_plan)
    elif args.operation == "sync-consumers":
        check_release(RELEASES / args.version)
        sync_consumers(args.version)
    else:
        check()


if __name__ == "__main__":
    main()
