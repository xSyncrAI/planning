"""CLI behavior, value stream and canonical encodings."""

import re
import subprocess
import sys

import pytest

from synthetic.stream import BASE32, Stream
from synthetic.tests.support import REPO
from synthetic.writers import csv_bytes, json_bytes


def run(*args):
    return subprocess.run([sys.executable, "-m", "synthetic", *args], cwd=REPO, capture_output=True, text=True)


def test_generate_refuses_non_empty_target(tmp_path):
    (tmp_path / "existing.txt").write_text("keep")
    result = run("generate", "--out", str(tmp_path))
    assert result.returncode == 2 and "not empty" in result.stderr
    assert [p.name for p in tmp_path.iterdir()] == ["existing.txt"]


def test_verify_names_changed_file(tmp_path):
    out = tmp_path / "out"
    assert run("generate", "--out", str(out)).returncode == 0
    target = next(out.glob("runtime/*/*/invoices.csv"))
    target.write_bytes(target.read_bytes() + b"x")
    result = run("verify", "--out", str(out))
    assert result.returncode == 1
    assert f"changed {target.relative_to(out).as_posix()}" in result.stderr


def test_describe_prints_aggregates_not_labels():
    """Aggregate counts are public (contract §19.4); per-case labels and plan IDs are not printed."""
    result = run("describe")
    assert result.returncode == 0
    assert '"cases": 69' in result.stdout
    assert not re.search(r"\b(DC|DF|DB)\d", result.stdout)
    for word in ("checks", "labels/", "unit_price_vs_po", "because"):
        assert word not in result.stdout


def test_golden_requires_explicit_write():
    result = run("golden")
    assert result.returncode == 2 and "--write" in result.stderr


def test_no_split_or_seed_option():
    help_text = run("generate", "--help").stdout
    assert "--seed" not in help_text and "held" not in help_text and "--split" not in help_text


def test_stream_is_deterministic_and_path_independent():
    seed = bytes(range(32))
    a, b = Stream(seed), Stream(seed)
    assert a.key("DB1/x") == b.key("DB1/x") and len(a.key("DB1/x")) == 26
    assert set(a.key("DB1/x")) <= set(BASE32)
    assert a.key("DB1/x") != a.key("DB1/y")
    assert a.digits("p", 6) == b.digits("p", 6) and a.digits("p", 6).isdigit()
    assert Stream(bytes(32)).key("DB1/x") != a.key("DB1/x")
    assert sorted(a.permutation("perm", list(range(10)))) == list(range(10))
    # Known value pins the documented SHA-256 construction (seed, NUL, path, NUL, counter).
    import hashlib

    assert a.block("p", 3) == hashlib.sha256(seed + b"\0p\0" + b"3").digest()


def test_csv_encoding():
    data = csv_bytes(["a", "b"], [["1,000", 'say "hi"'], ["", "x"]])
    assert data == b'a,b\r\n"1,000","say ""hi"""\r\n,x\r\n'
    with pytest.raises(ValueError):
        csv_bytes(["a"], [["1", "2"]])


def test_json_encoding_rejects_floats():
    assert json_bytes({"b": "1.50", "a": [1]}) == b'{\n  "a": [\n    1\n  ],\n  "b": "1.50"\n}\n'
    with pytest.raises(TypeError):
        json_bytes({"x": 1.5})
