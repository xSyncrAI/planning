"""Disposable seeds and temporary roots only; tests never read a real sealed root."""

import json
import secrets
import shutil
from pathlib import Path

import pytest

from synthetic.heldout import seal as sealing


@pytest.fixture(scope="session")
def dev():
    return sealing.development_reference()


def sealed_root(base, dev, seed=None, version="v0.1-heldout-1", commitments=None):
    root = base / "private"
    sealing.init(root)
    if seed is not None:
        (root / "evaluator" / "seed").chmod(0o600)
        (root / "evaluator" / "seed").write_bytes(seed)
    commitments = commitments or base / "commitments"
    original = sealing.development_reference
    sealing.development_reference = lambda: dev
    try:
        record = sealing.seal(root, version, publish=True, commitments=commitments)
    finally:
        sealing.development_reference = original
    return root, record


@pytest.fixture(scope="session")
def sealed(tmp_path_factory, dev):
    base = tmp_path_factory.mktemp("sealed")
    root, record = sealed_root(base, dev)
    return {"root": root, "record": record, "base": base}


@pytest.fixture(scope="session")
def tree(sealed):
    root = sealed["root"]

    def read(prefix):
        top = root / prefix
        return {p.relative_to(top).as_posix(): p.read_bytes() for p in sorted(top.rglob("*")) if p.is_file()}

    return {
        "structured": read("evaluator/structured"),
        "rendered": read("evaluator/rendered"),
        "runtime": read("runtime-inputs"),
        "ids": json.loads((root / "evaluator/sealed-ids.json").read_text()),
    }


@pytest.fixture
def copy_of(sealed, tmp_path):
    """Each call returns a fresh owner-only copy of the disposable sealed root."""
    counter = iter(range(1000))

    def make():
        target = tmp_path / f"copy{next(counter)}"
        shutil.copytree(sealed["root"], target, symlinks=True)
        return target

    return make


def fresh_seed():
    return secrets.token_bytes(32)


REPO = Path(__file__).resolve().parents[3]
