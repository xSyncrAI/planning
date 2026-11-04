"""Build, verify and copy demo inputs from the public v0.1 development dataset (design D8).

Only the files named by each selected plan are copied, and no evaluator file is copied. The dataset
is fixed; there is no dataset, split or generation option here. Services cannot reach this package.
"""

import csv
import hashlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from synthetic import datasets
from synthetic.build import load_catalogue
from synthetic.render.checks import leak_problems

ROOT = Path(__file__).resolve().parents[2]
DATASET = "v0.1"
ASSIGNMENTS = {"alder": ("DB1", "csv"), "birch": ("DB2", "pdf")}
EXPECTED = {"alder": {".csv": 4, ".eml": 2}, "birch": {".csv": 3, ".pdf": 1}}
MANIFEST_KIND = "xsyncrai-demo-prepared-inputs"
SAFE_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*")
IDENTIFIER_COLUMN = re.compile(r"(^|_)(id|number|name)$")


class PrepareError(Exception):
    """A failed check. The message names it, and the batch selection never reaches output files."""


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _json_bytes(value):
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def _run(step, *command):
    result = subprocess.run([sys.executable, *command], cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        raise PrepareError(f"{step} failed")
    return result.stdout


def build_verified_source(work):
    """A fresh build, through the existing commands. A failure stops here; no golden is written."""
    source, rendered = work / "source", work / "rendered"
    _run("fixture generation", "-m", "synthetic", "generate", "--dataset", DATASET, "--out", str(source))
    _run("fixture verification", "-m", "synthetic", "verify", "--dataset", DATASET, "--out", str(source))
    _run(
        "fixture rendering",
        "-m",
        "synthetic.render",
        "generate",
        "--dataset",
        DATASET,
        "--source",
        str(source),
        "--out",
        str(rendered),
    )
    verified = _run(
        "render verification", "-m", "synthetic.render", "verify", "--dataset", DATASET, "--out", str(rendered)
    )
    return rendered, "toolchain_drift" not in verified


def select(rendered, alias):
    """The approved batch's initial plan: no occurrence that a scripted step introduces."""
    batch, run = ASSIGNMENTS[alias]
    plan_map = json.loads((rendered / "evaluation" / "plan-map.json").read_text())
    token = plan_map["batches"][batch]["token"]
    plan = json.loads((rendered / "runtime" / token / "plans" / f"{run}.json").read_text())
    occurrences = [o for o in plan["occurrences"] if not o["deferred"]]
    return rendered / "runtime" / token, {"occurrences": occurrences}


def copy_inputs(rendered, destination, alias):
    source, plan = select(rendered, alias)
    entries, counts = [], {}
    for occurrence in plan["occurrences"]:
        key = occurrence["occurrence_key"]
        for entry in occurrence["files"]:
            name = entry["file_name"]
            if not SAFE_NAME.fullmatch(name) or not SAFE_NAME.fullmatch(key):
                raise PrepareError(f"{alias}: unsafe plan entry")
            data = (source / key / name).read_bytes()
            if _sha(data) != entry["sha256"] or len(data) != entry["bytes"]:
                raise PrepareError(f"{alias}: {name} differs from its plan")
            target = destination / alias / key / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            suffix = Path(name).suffix
            counts[suffix] = counts.get(suffix, 0) + 1
            entries.append({"path": f"{alias}/{key}/{name}", "bytes": len(data), "sha256": entry["sha256"]})
    if counts != EXPECTED[alias]:
        raise PrepareError(f"{alias}: fresh build disagrees with the approved inventory")
    plan_bytes = _json_bytes(plan)
    (destination / alias / "plan.json").write_bytes(plan_bytes)
    entries.append({"path": f"{alias}/plan.json", "bytes": len(plan_bytes), "sha256": _sha(plan_bytes)})
    return sorted(entries, key=lambda item: item["path"])


def forbidden_values():
    """The public development seed and its ID must not reach prepared files."""
    seed = load_catalogue(datasets.catalogue_root(DATASET))["seed"]["seed_hex"]
    return [seed, _sha(bytes.fromhex(seed))[:16]]


def scan_problems(root):
    """Evaluator identifiers and vocabulary, unlisted files, and digests that differ."""
    problems = []
    manifest_path = root / "manifest.json"
    if not manifest_path.is_file():
        return ["manifest.json: missing"]
    manifest = json.loads(manifest_path.read_text())
    listed = {e["path"]: e for org in manifest["organizations"].values() for e in org["files"]}
    forbidden = forbidden_values()
    for path in sorted(p for p in root.rglob("*") if p.is_file() or p.is_symlink()):
        name = path.relative_to(root).as_posix()
        if name != "manifest.json" and name not in listed:
            problems.append(f"{name}: not in the manifest")
        data = path.read_bytes()
        if name in listed and _sha(data) != listed[name]["sha256"]:
            problems.append(f"{name}: differs from the manifest")
        problems += [
            re.sub(r": matches .*", ": holds evaluator material", p) for p in leak_problems(name, data, forbidden)
        ]
    problems += [f"{name}: missing" for name in sorted(listed) if not (root / name).is_file()]
    return sorted(set(problems))


def _identifiers(root, alias):
    values = set()
    for path in (root / alias).rglob("*.csv"):
        for row in csv.DictReader(io.StringIO(path.read_bytes().decode("utf-8"), newline="")):
            values |= {value for column, value in row.items() if value and IDENTIFIER_COLUMN.search(column or "")}
    return values


def shared_identifiers(root):
    aliases = sorted(ASSIGNMENTS)
    return sorted(_identifiers(root, aliases[0]) & _identifiers(root, aliases[1]))


def stage(staging, *, builder=build_verified_source):
    """Fixture inventory step of the preflight. Writes only into the given staging folder."""
    staging = Path(staging)
    if staging.exists() and any(staging.iterdir()):
        raise PrepareError("staging folder is not empty")
    with tempfile.TemporaryDirectory(prefix="xsyncrai-demo-build-") as work:
        rendered, compared = builder(Path(work))
        staging.mkdir(parents=True, exist_ok=True)
        organizations = {alias: {"files": copy_inputs(rendered, staging, alias)} for alias in sorted(ASSIGNMENTS)}
    manifest = {
        "kind": MANIFEST_KIND,
        "dataset_version": DATASET,
        "submitted": False,
        "pdf_bytes_compared_with_golden": compared,
        "organizations": organizations,
    }
    (staging / "manifest.json").write_bytes(_json_bytes(manifest))
    problems = scan_problems(staging)
    if problems:
        raise PrepareError("prepared files failed the scan: " + "; ".join(problems))
    if shared_identifiers(staging):
        raise PrepareError("organizations share an identifier")
    return manifest


def check_output(out):
    """Refuse a folder that this tool did not write: it is never replaced or removed."""
    out = Path(out)
    if out.is_symlink():
        raise PrepareError("output folder is a symbolic link")
    if not out.exists():
        return
    if not out.is_dir():
        raise PrepareError("output path is not a folder")
    if not any(out.iterdir()):
        return
    try:
        manifest = json.loads((out / "manifest.json").read_text())
        if manifest.get("kind") != MANIFEST_KIND:
            raise ValueError
    except (OSError, ValueError):
        raise PrepareError("output folder holds unknown content") from None
    if scan_problems(out):
        raise PrepareError("output folder holds unknown content")


def _tree(root):
    return {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(root.rglob("*")) if p.is_file()}


def publish(staging, out):
    """Replace only this tool's own output. Identical content is left untouched."""
    staging, out = Path(staging), Path(out)
    check_output(out)
    problems = scan_problems(staging)
    if problems:
        raise PrepareError("prepared files failed the scan: " + "; ".join(problems))
    if out.exists() and _tree(out) == _tree(staging):
        return False
    out.parent.mkdir(parents=True, exist_ok=True)
    incoming = Path(tempfile.mkdtemp(prefix=".demo-incoming-", dir=out.parent))
    shutil.copytree(staging, incoming, dirs_exist_ok=True)
    if out.exists():
        outgoing = Path(tempfile.mkdtemp(prefix=".demo-outgoing-", dir=out.parent))
        out.replace(outgoing / "previous")
        incoming.replace(out)
        shutil.rmtree(outgoing)
    else:
        incoming.replace(out)
    return True
