"""Build disposable public development cohorts in the evaluator tree format."""

import hashlib
import os
from pathlib import Path

from synthetic.evaluation import EvaluationError
from synthetic.evaluation.private import canonical, compose_boundaries, guard_root


def build(root, dataset="v0.1"):
    from synthetic.__main__ import generated_files
    from synthetic.heldout.seal import runtime_inputs
    from synthetic.render.__main__ import profile_for, verify
    from synthetic.render.build import generate

    if dataset not in {"v0.1", "v0.2"}:
        raise EvaluationError("unsupported_development_dataset")
    root = guard_root(root, forbidden=compose_boundaries(), create=True)
    if any(root.iterdir()):
        raise EvaluationError("development_root_not_empty")
    _, structured = generated_files(dataset)
    for relative, data in structured.items():
        write(root, "evaluator/structured/" + relative, data)
    rendered = generate(root / "evaluator/structured", profile_for(dataset))
    for relative, data in rendered.items():
        write(root, "evaluator/rendered/" + relative, data)
    from synthetic import datasets

    defects, drift = verify(root / "evaluator/rendered", datasets.render_golden_path(dataset))
    if defects:
        raise EvaluationError("development_verification_failed")
    for relative, data in runtime_inputs(structured, rendered).items():
        write(root, "runtime-inputs/" + relative, data)
    receipt = dict(
        kind="development", sealed_version=dataset + "-development", files=inventory(root), toolchain_drift=bool(drift)
    )
    write(root, "development.json", canonical(receipt))
    return receipt


def write(root, relative, data):
    path = root / relative
    pending = []
    parent = path.parent
    while parent != root and not parent.exists():
        pending.append(parent)
        parent = parent.parent
    for parent in reversed(pending):
        parent.mkdir(mode=0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(data)


def inventory(root):
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path(root).rglob("*"))
        if p.is_file() and p.name != "development.json"
    }
