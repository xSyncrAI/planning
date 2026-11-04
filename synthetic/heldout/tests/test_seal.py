"""Private-root guards, reproducible sealing, commitment contents, tamper detection, quiet output."""

import json
import os
import re
import stat
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

from synthetic.heldout import seal as sealing
from synthetic.heldout.tests.conftest import REPO, fresh_seed, sealed_root


@pytest.mark.parametrize("inside", ["", "output/heldout", "synthetic/heldout/private"])
def test_root_inside_repository_is_refused(inside):
    with pytest.raises(sealing.SealError, match="inside the repository"):
        sealing.init(REPO / inside if inside else REPO)


def test_root_containing_repository_or_bind_source_is_refused(tmp_path, monkeypatch):
    assert "contains the repository" in " ".join(sealing.placement_problems(REPO.parent))
    config = tmp_path / "compose-config"
    config.mkdir()
    monkeypatch.setenv("SYNCRAI_CONFIG_DIR", str(config))
    assert sealing.placement_problems(config / "heldout")
    assert sealing.placement_problems(tmp_path / "elsewhere") == []


def test_init_creates_owner_only_seed_and_refuses_overwrite(tmp_path):
    root = tmp_path / "root"
    sealing.init(root)
    seed = root / "evaluator" / "seed"
    assert len(seed.read_bytes()) == 32
    for path in (root, root / "evaluator", seed):
        assert stat.S_IMODE(path.stat().st_mode) & 0o077 == 0
    with pytest.raises(sealing.SealError, match="already exists"):
        sealing.init(root)


def _snapshot(path):
    """Mode and contents of a target directory, without following anything inside it."""
    entries = sorted(p.relative_to(path).as_posix() for p in path.rglob("*"))
    return stat.S_IMODE(path.stat().st_mode), entries


@pytest.fixture(params=["outside", "checkout"])
def target(request, tmp_path):
    """An empty directory a symlink points at, outside the root and (in ignored `output/`) inside the checkout."""
    if request.param == "outside":
        path = tmp_path / "target"
        path.mkdir()
        path.chmod(0o755)
        yield path
        return
    (REPO / "output").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=REPO / "output", prefix="heldout-symlink-test-") as name:
        path = Path(name)
        path.chmod(0o755)
        yield path


def _assert_no_seed(root, target, before):
    assert not os.path.lexists(target / "seed")
    assert not os.path.lexists(target / "evaluator")
    assert _snapshot(target) == before
    assert not os.path.lexists(root / "evaluator" / "seed")


def test_init_refuses_evaluator_symlink_without_touching_either_side(tmp_path, target):
    root = tmp_path / "root"
    root.mkdir()
    root.chmod(0o755)
    (root / "evaluator").symlink_to(target, target_is_directory=True)
    before = _snapshot(target)
    with pytest.raises(sealing.SealError, match="evaluator directory is a symlink"):
        sealing.init(root)
    _assert_no_seed(root, target, before)
    assert (root / "evaluator").is_symlink()
    assert stat.S_IMODE(root.stat().st_mode) == 0o755


def test_init_refuses_root_symlink_without_touching_the_target(tmp_path, target):
    root = tmp_path / "root"
    root.symlink_to(target, target_is_directory=True)
    before = _snapshot(target)
    with pytest.raises(sealing.SealError, match="private root is a symlink|inside the repository"):
        sealing.init(root)
    _assert_no_seed(root, target, before)
    assert root.is_symlink()


def test_init_refuses_root_below_a_symlink_into_the_checkout(tmp_path):
    (REPO / "output").mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=REPO / "output", prefix="heldout-symlink-test-") as name:
        link = tmp_path / "link"
        link.symlink_to(name, target_is_directory=True)
        with pytest.raises(sealing.SealError, match="inside the repository"):
            sealing.init(link / "root")
        assert list(Path(name).iterdir()) == []


@pytest.mark.parametrize("name", ["root", "evaluator", "seed"])
def test_init_refuses_dangling_symlinks_without_creating_their_targets(tmp_path, name):
    root = tmp_path / "root"
    missing = tmp_path / "missing"
    if name == "root":
        root.symlink_to(missing)
    else:
        (root / "evaluator" if name == "seed" else root).mkdir(parents=True)
        (root / "evaluator" / "seed" if name == "seed" else root / "evaluator").symlink_to(missing)
    with pytest.raises(sealing.SealError, match="is a symlink"):
        sealing.init(root)
    assert not os.path.lexists(missing)


@pytest.mark.parametrize("name", ["root", "evaluator"])
def test_init_refuses_a_file_in_place_of_a_directory(tmp_path, name):
    root = tmp_path / "root"
    if name == "root":
        root.write_bytes(b"keep")
        occupied = root
    else:
        root.mkdir()
        occupied = root / "evaluator"
        occupied.write_bytes(b"keep")
    occupied.chmod(0o644)
    with pytest.raises(sealing.SealError, match="not a directory"):
        sealing.init(root)
    assert occupied.read_bytes() == b"keep"
    assert stat.S_IMODE(occupied.stat().st_mode) == 0o644


def test_refused_existing_seed_leaves_a_loose_root_untouched(tmp_path):
    root = tmp_path / "root"
    sealing.init(root)
    seed = root / "evaluator" / "seed"
    data = seed.read_bytes()
    root.chmod(0o750)
    with pytest.raises(sealing.SealError, match="already exists"):
        sealing.init(root)
    assert seed.read_bytes() == data
    assert stat.S_IMODE(root.stat().st_mode) == 0o750


def test_seal_refuses_symlinked_root_and_evaluator(tmp_path):
    real = tmp_path / "real"
    sealing.init(real)
    linked_root = tmp_path / "linked-root"
    linked_root.symlink_to(real, target_is_directory=True)
    with pytest.raises(sealing.SealError, match="symlink in private root"):
        sealing.seal(linked_root, "v0.1-heldout-1", commitments=tmp_path / "c")
    holder = tmp_path / "holder"
    holder.mkdir(mode=0o700)
    (holder / "evaluator").symlink_to(real / "evaluator", target_is_directory=True)
    with pytest.raises(sealing.SealError, match="symlink in private root"):
        sealing.seal(holder, "v0.1-heldout-1", commitments=tmp_path / "c")
    assert [p.name for p in (real / "evaluator").iterdir()] == ["seed"]


def test_loose_permissions_are_refused(tmp_path):
    root = tmp_path / "root"
    sealing.init(root)
    (root / "evaluator").chmod(0o755)
    with pytest.raises(sealing.SealError, match="group or others"):
        sealing.seal(root, "v0.1-heldout-1", commitments=tmp_path / "c")


def test_sealed_tree_is_owner_only_and_separated(sealed):
    root = sealed["root"]
    assert sealing.permission_problems(root) == []
    assert {p.name for p in (root / "evaluator").iterdir()} == {
        "seed",
        "seal.json",
        "structured",
        "rendered",
        "sealed-ids.json",
    }
    assert (root / "runtime-inputs").is_dir()


def test_reseal_is_byte_identical_and_seeds_differ(tmp_path, dev):
    seed = fresh_seed()
    a_root, a = sealed_root(tmp_path / "a", dev, seed)
    b_root, b = sealed_root(tmp_path / "b", dev, seed)
    assert a == b
    assert (a_root / "evaluator/seal.json").read_bytes() == (b_root / "evaluator/seal.json").read_bytes()
    _, c = sealed_root(tmp_path / "c", dev, fresh_seed())
    assert c["commitment"] != a["commitment"]


def test_public_record_reveals_no_seed_path_or_file_digest(sealed):
    record = sealed["record"]
    seed = (sealed["root"] / "evaluator" / "seed").read_bytes()
    text = json.dumps(record)
    assert set(record) == {
        "format",
        "sealed_version",
        "dataset_version",
        "versions",
        "toolchain",
        "plan_counts",
        "algorithm",
        "commitment",
    }
    assert seed.hex() not in text
    import hashlib

    assert hashlib.sha256(seed).hexdigest() not in text
    assert str(sealed["root"]) not in text and "private" not in text and "/" not in record["commitment"]
    public_digests = {record["commitment"], record["toolchain"]["metrics_sha256"]}  # commitment and public font asset
    assert set(re.findall(r"\b[0-9a-f]{64}\b", text)) == public_digests
    published = json.loads((sealed["base"] / "commitments" / "v0.1-heldout-1.json").read_text())
    assert published == record


def test_verify_detects_changed_missing_and_extra_files(copy_of, sealed):
    record = sealed["record"]
    assert sealing.verify(copy_of(), record) == []
    root = copy_of()
    pdf = next((root / "runtime-inputs").rglob("invoice.pdf"))
    rel = pdf.relative_to(root).as_posix()
    pdf.write_bytes(pdf.read_bytes() + b"%")
    assert f"changed {rel}" in sealing.verify(root, record)
    pdf.unlink()
    extra = root / "runtime-inputs" / "extra.csv"
    extra.write_bytes(b"x")
    extra.chmod(0o600)
    problems = sealing.verify(root, record)
    assert f"missing {rel}" in problems and "unexpected runtime-inputs/extra.csv" in problems


def test_verify_detects_edited_seal_substituted_seed_and_edited_record(copy_of, sealed):
    import hashlib

    record = sealed["record"]
    root = copy_of()
    seal_path = root / "evaluator" / "seal.json"
    seal = json.loads(seal_path.read_text())
    first = sorted(seal["files"])[0]
    target = root / first
    target.write_bytes(target.read_bytes() + b" ")
    seal["files"][first] = [target.stat().st_size, hashlib.sha256(target.read_bytes()).hexdigest()]
    seal_path.write_bytes(sealing.json_bytes(seal))
    assert sealing.verify(root, record) == ["commitment mismatch: seal record, seed or public commitment changed"]
    root = copy_of()
    (root / "evaluator" / "seed").write_bytes(fresh_seed())
    assert "commitment mismatch" in " ".join(sealing.verify(root, record))
    assert "commitment mismatch" in " ".join(sealing.verify(copy_of(), {**record, "commitment": "0" * 64}))
    edited = {**record, "plan_counts": {**record["plan_counts"], "cases": 17}}
    assert "public commitment fields differ" in " ".join(sealing.verify(copy_of(), edited))


def test_cli_output_reveals_nothing(tmp_path, dev):
    root = tmp_path / "root"
    env = dict(os.environ)

    def run(*args):
        return subprocess.run(
            [sys.executable, "-m", "synthetic.heldout", *args], cwd=REPO, env=env, capture_output=True, text=True
        )

    first = run("init", "--version", "v0.1-heldout-7", "--private-root", str(root))
    assert first.returncode == 0, first.stderr
    sealed = run("seal", "--version", "v0.1-heldout-7", "--private-root", str(root))
    assert sealed.returncode == 0, sealed.stderr
    output = first.stdout + first.stderr + sealed.stdout + sealed.stderr
    seed = (root / "evaluator" / "seed").read_bytes()
    ids = json.loads((root / "evaluator" / "sealed-ids.json").read_text())["ids"]
    assert seed.hex() not in output and str(root) not in output and str(tmp_path) not in output
    assert not any(i in output for i in ids) and not any(v in output for v in ids.values())
    assert not re.search(r"(SUP|PO|INV|ITM|RCV)-\d", output)
    assert re.search(r"commitment [0-9a-f]{64}", output)
    assert not (sealing.COMMITMENTS / "v0.1-heldout-7.json").exists()


def test_publish_refuses_overwrite(tmp_path, dev):
    commitments = tmp_path / "commitments"
    sealed_root(tmp_path / "one", dev, commitments=commitments)
    with pytest.raises(sealing.SealError, match="already exists"):
        sealed_root(tmp_path / "two", dev, commitments=commitments)


def test_public_commands_refuse_held_out_material(sealed, tmp_path):
    structured = sealed["root"] / "evaluator" / "structured"
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "synthetic.render",
            "generate",
            "--source",
            str(structured),
            "--out",
            str(tmp_path / "out"),
        ],
        cwd=REPO,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 3 and "does not verify against its golden digests" in result.stderr
    for module in ("synthetic", "synthetic.render"):
        text = subprocess.run([sys.executable, "-m", module, "--help"], cwd=REPO, capture_output=True, text=True).stdout
        assert "--private-root" not in text and "held_out" not in text
