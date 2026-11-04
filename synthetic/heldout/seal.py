"""Private root, sealing, public commitment and verification (design D2, D5).

Nothing here prints or returns a concrete held-out value, label, mapping, seed or private path.
"""

import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import stat
import tempfile
from pathlib import Path

from synthetic import DATASET_VERSION, GENERATOR_VERSION
from synthetic.build import Generator, _scan_held_out, load_catalogue
from synthetic.build import write_tree as write_017
from synthetic.heldout import TOOL_VERSION, checks, templates
from synthetic.heldout import catalogue as heldout_catalogue
from synthetic.heldout.plan import MANIFEST, read_plan
from synthetic.render import RENDERER_VERSION
from synthetic.render import build as render_build
from synthetic.writers import json_bytes

REPO = Path(__file__).resolve().parents[2]
COMMITMENTS = Path(__file__).resolve().parent / "commitments"
VERSION = re.compile(r"v0\.1-heldout-\d+")
SEED_BYTES = 32
KEY_LABEL = b"xsyncrai/heldout/commitment/v1"
ALGORITHM = (
    "HMAC-SHA256(key=HMAC-SHA256(seed, 'xsyncrai/heldout/commitment/v1'), message=canonical evaluator/seal.json)"
)
UNSEALED = {"evaluator/seed", "evaluator/seal.json"}
PLACEMENT = {"XE1": ("initial", None), "XE2": ("initial", None)}
SPANS = {"XE1": render_build.EVIDENCE_SPANS["E04"], "XE2": render_build.EVIDENCE_SPANS["E10"]}


class SealError(Exception):
    pass


def default_root(version):
    return Path.home() / ".xsyncrai" / "private" / "heldout" / version


# ----- placement and permissions -----------------------------------------------------------------------
def _compose_sources():
    """Resolved Compose build contexts and bind sources (environment interpolation as Compose applies it)."""
    text = (REPO / "compose.yaml").read_text()
    out = []
    for raw in re.findall(r"context: (\S+)", text) + re.findall(r"^    build: (\S+)$", text, re.M):
        out.append((REPO / raw).resolve())
    for raw in re.findall(r"source: (\S+)", text):
        match = re.fullmatch(r"\$\{(\w+):-([^}]*)\}", raw)
        value = os.environ.get(match.group(1)) or match.group(2) if match else raw
        path = Path(value).expanduser()
        out.append((path if path.is_absolute() else REPO / path).resolve())
    return out


def placement_problems(root):
    root = Path(root).expanduser().resolve()
    repo = REPO.resolve()
    problems = []
    if root == repo or repo in root.parents:
        problems.append("private root is inside the repository")
    if root in repo.parents:
        problems.append("private root contains the repository")
    for source in _compose_sources():
        if root == source or source in root.parents:
            problems.append("private root is inside a Docker build context or Compose bind source")
            break
    return problems


def permission_problems(root):
    root = Path(root)
    problems = []
    for path in [root, *sorted(root.rglob("*"))]:
        mode = stat.S_IMODE(path.lstat().st_mode)
        if path.is_symlink():
            problems.append(f"symlink in private root: {path.relative_to(root)}")
        elif mode & 0o077:
            problems.append(f"accessible to group or others: {path.relative_to(root) if path != root else '.'}")
    return problems


def _is_real_directory(path):
    return stat.S_ISDIR(path.lstat().st_mode)


def existing_path_problems(root):
    """Why an existing root, evaluator directory or seed path is unsafe; never follows a symlink."""
    evaluator = root / "evaluator"
    seed = evaluator / "seed"
    for label, path in (("private root", root), ("evaluator directory", evaluator)):
        if os.path.lexists(path) and not _is_real_directory(path):
            return [f"{label} is a symlink or not a directory"]
        if not os.path.lexists(path):
            return []
    if os.path.lexists(seed) and not stat.S_ISREG(seed.lstat().st_mode):
        return ["evaluator seed path is a symlink or not a regular file"]
    return []


def _mkdir(path):
    try:
        path.mkdir(mode=0o700, parents=False)
    except FileExistsError:
        if not _is_real_directory(path):
            raise SealError("refusing a symlink or non-directory in the private root") from None
    path.chmod(0o700)


def _write(root, rel, data):
    path = root / rel
    for parent in reversed([p for p in path.relative_to(root).parents if str(p) != "."]):
        _mkdir(root / parent)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)


def init(root):
    root = Path(root).expanduser()
    problems = placement_problems(root) + existing_path_problems(root)
    if problems:
        raise SealError("; ".join(problems))
    if (root / "evaluator" / "seed").exists():
        raise SealError("a seed already exists; refusing to overwrite it")
    root.parent.mkdir(parents=True, exist_ok=True)
    _mkdir(root)
    _write(root, "evaluator/seed", secrets.token_bytes(SEED_BYTES))


# ----- development reference (public) ---------------------------------------------------------------
def development_reference():
    """Development identities to avoid, generated in memory from the public catalogue and renderer."""
    catalogue = load_catalogue()
    generator = Generator(catalogue)
    files = generator.generate()
    with tempfile.TemporaryDirectory() as tmp:
        write_017(files, Path(tmp) / "development")
        rendered = render_build.generate(Path(tmp) / "development")
    registry = {kind: set(values) for kind, values in generator.registry.items()}
    return {
        "catalogue": catalogue,
        "registry": registry,
        "reserved": registry | {"supplier_base": set(generator.base_names.values())},
        "bases": set(generator.base_names.values()),
        "keys": registry.get("occurrence_key", set())
        | registry.get("document_key", set())
        | registry.get("batch_token", set()),
        "render_keys": set(json.loads(rendered["evaluation/registry.json"])["render_keys"]),
        "message_ids": checks.message_ids(files),
        "pricing_events": checks.pricing_events(generator),
    }


# ----- build ---------------------------------------------------------------------------------------------
def _profile(catalogue, files, kwargs, steps):
    def verify(root):
        actual = {p.relative_to(root).as_posix(): p.read_bytes() for p in sorted(Path(root).rglob("*")) if p.is_file()}
        if actual != files:
            raise render_build.RenderError("held-out structured tree differs from the generated files")
        return catalogue, json.loads(files["dataset.json"]), None

    email_step = next(s for s, spec in steps.items() if spec.get("resolve_issue", {}).get("evidence_message"))

    def step_evidence(renderer):
        (entry,) = [e for e in renderer.plan_map["messages"]["XE2"] if e["run"] == "csv"]
        return {email_step: {"evidence": renderer.targets[entry["document_key"]]["spans"], "ingested_at": "initial"}}

    return render_build.Profile(
        name="held_out",
        verify=verify,
        overlay=None,
        placement=PLACEMENT,
        spans=SPANS,
        notice="XE1",
        step_evidence=step_evidence,
        generator_kwargs=kwargs,
    )


def build(root, seed, dev):
    """Generate and render into `root/evaluator` and `root/runtime-inputs`; returns build facts."""
    plan = read_plan()
    catalogue, private_map = heldout_catalogue.build(seed, plan, dev["catalogue"])
    _scan_held_out({k: v for k, v in catalogue.items() if k != "seed"}, "held-out catalogue")
    kwargs = {
        "split": "held_out",
        "reserved": dev["reserved"],
        "windows": templates.WINDOWS,
        "case_pattern": heldout_catalogue.CASE_PATTERN,
    }
    generator = Generator(catalogue, **kwargs)
    files = generator.generate()
    for rel, data in files.items():
        _write(root, f"evaluator/structured/{rel}", data)
    profile = _profile(catalogue, files, kwargs, catalogue["steps"])
    rendered = render_build.generate(root / "evaluator" / "structured", profile)
    for rel, data in rendered.items():
        _write(root, f"evaluator/rendered/{rel}", data)
    runtime = runtime_inputs(files, rendered)
    for rel, data in runtime.items():
        _write(root, f"runtime-inputs/{rel}", data)
    _write(root, "evaluator/sealed-ids.json", json_bytes(private_map))
    forbidden = [seed.hex(), json.loads(files["dataset.json"])["seed_id"], *private_map["ids"]]
    problems = (
        checks.conformance_problems(plan, files, rendered, private_map)
        + checks.family_problems(files, generator, plan, private_map)
        + checks.overlap_problems(
            generator, files, json.loads(rendered["evaluation/registry.json"])["render_keys"], dev
        )
        + checks.leak_scan(runtime, forbidden)
        + checks.pdf_check(rendered)
    )
    return {
        "plan": plan,
        "files": files,
        "rendered": rendered,
        "runtime": runtime,
        "problems": problems,
        "generator": generator,
        "private_map": private_map,
    }


def runtime_inputs(files, rendered):
    """Submittable documents and plans only: the supplemented CSV plan where 018 wrote one, else 017's."""
    out = {}
    tokens = sorted({p.split("/")[1] for p in files if p.startswith("runtime/")})
    for token in tokens:
        supplemented = f"runtime/{token}/plans/csv.json" in rendered
        for path, data in files.items():
            if path.startswith(f"runtime/{token}/") and not supplemented:
                rel = path[len("runtime/") :]
                out[rel.replace("/ingestion.json", "/plans/csv.json") if rel.endswith("/ingestion.json") else rel] = (
                    data
                )
        for path, data in rendered.items():
            if path.startswith(f"runtime/{token}/"):
                out[path[len("runtime/") :]] = data
    return out


# ----- seal, commitment, verification ---------------------------------------------------------------
def _sealed_files(root):
    found = {}
    for top in ("evaluator", "runtime-inputs"):
        for path in sorted((root / top).rglob("*")):
            rel = path.relative_to(root).as_posix()
            if path.is_file() and rel not in UNSEALED:
                data = path.read_bytes()
                found[rel] = [len(data), hashlib.sha256(data).hexdigest()]
    return found


def _key(seed):
    return hmac.new(seed, KEY_LABEL, hashlib.sha256).digest()


def commitment_of(seed, seal_bytes):
    return hmac.new(_key(seed), seal_bytes, hashlib.sha256).hexdigest()


def plan_counts(plan):
    cases = plan["cases"]
    outcomes = {}
    for case in cases:
        outcomes[case["initial_outcome"]] = outcomes.get(case["initial_outcome"], 0) + 1
    return {
        "cases": len(cases),
        "families": len({c["family"] for c in cases}),
        "batches": len({c["batch"] for c in cases}),
        "path_runs": sum(len(c["paths"]) for c in cases),
        "initial_outcomes": outcomes,
        "action_steps": len(plan["steps"]),
    }


def _load_seed(root):
    path = Path(root) / "evaluator" / "seed"
    if not path.is_file():
        raise SealError("no seed in the private root; run init first")
    seed = path.read_bytes()
    if len(seed) != SEED_BYTES:
        raise SealError("the private seed has the wrong length")
    return seed


def seal(root, version, publish=False, commitments=COMMITMENTS):
    root = Path(root).expanduser()
    if not VERSION.fullmatch(version):
        raise SealError("version must look like v0.1-heldout-<n>")
    problems = placement_problems(root) + (permission_problems(root) if root.exists() else ["private root missing"])
    if problems:
        raise SealError("; ".join(problems))
    seed = _load_seed(root)
    present = [p for p in (root / "evaluator").iterdir() if p.name != "seed"]
    if present or (root / "runtime-inputs").exists():
        raise SealError("the private root already holds generated material; use a fresh root per version")
    record_path = commitments / f"{version}.json"
    if publish and record_path.exists():
        raise SealError("a public commitment for this version already exists")
    try:
        result = build(root, seed, development_reference())
        if result["problems"]:
            raise SealError("sealing checks failed: " + "; ".join(result["problems"]))
        chain = render_build.toolchain()
        seal_record = {
            "format": "xsyncrai-heldout-seal/v1",
            "sealed_version": version,
            "dataset_version": DATASET_VERSION,
            "versions": {"generator": GENERATOR_VERSION, "renderer": RENDERER_VERSION, "heldout_tool": TOOL_VERSION},
            "toolchain": render_build.fingerprint_key(chain),
            "digests": {
                "templates": hashlib.sha256(Path(templates.__file__).read_bytes()).hexdigest(),
                "manifest": hashlib.sha256(MANIFEST.read_bytes()).hexdigest(),
                "development_catalogue": load_catalogue()["digest"],
                "heldout_catalogue": json.loads(result["files"]["dataset.json"])["catalogue_digest"],
            },
            "counts": plan_counts(result["plan"]),
            "files": _sealed_files(root),
        }
        seal_bytes = json_bytes(seal_record)
        _write(root, "evaluator/seal.json", seal_bytes)
    except Exception:
        for top in ("runtime-inputs",):
            shutil.rmtree(root / top, ignore_errors=True)
        for child in (root / "evaluator").iterdir():
            if child.name != "seed":
                shutil.rmtree(child) if child.is_dir() else child.unlink()
        raise
    record = public_record(seal_record, commitment_of(seed, seal_bytes))
    _write(root, "commitment.json", json_bytes(record))
    if publish:
        commitments.mkdir(exist_ok=True)
        record_path.write_bytes(json_bytes(record))
    return record


def public_record(seal_record, commitment):
    return {
        "format": "xsyncrai-heldout-commitment/v1",
        "sealed_version": seal_record["sealed_version"],
        "dataset_version": seal_record["dataset_version"],
        "versions": seal_record["versions"],
        "toolchain": seal_record["toolchain"],
        "plan_counts": seal_record["counts"],
        "algorithm": ALGORITHM,
        "commitment": commitment,
    }


def verify(root, record):
    """Problems (relative paths and classes only); empty when the private root matches its commitment."""
    root = Path(root).expanduser()
    problems = placement_problems(root)
    if not root.exists():
        return problems + ["private root missing"]
    problems += permission_problems(root)
    seed = _load_seed(root)
    seal_path = root / "evaluator" / "seal.json"
    if not seal_path.is_file():
        return problems + ["seal record missing"]
    seal_bytes = seal_path.read_bytes()
    seal_record = json.loads(seal_bytes)
    sealed, actual = seal_record["files"], _sealed_files(root)
    for rel in sorted(set(sealed) | set(actual)):
        if rel not in actual:
            problems.append(f"missing {rel}")
        elif rel not in sealed:
            problems.append(f"unexpected {rel}")
        elif sealed[rel] != actual[rel]:
            problems.append(f"changed {rel}")
    if not hmac.compare_digest(commitment_of(seed, seal_bytes), record.get("commitment", "")):
        problems.append("commitment mismatch: seal record, seed or public commitment changed")
    if public_record(seal_record, record.get("commitment", "")) != record:
        problems.append("public commitment fields differ from the seal record")
    return problems
