"""Private-root guards, reproducible sealing, commitment contents, tamper detection, quiet output."""

import json
import os
import re
import stat
import subprocess
import sys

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
