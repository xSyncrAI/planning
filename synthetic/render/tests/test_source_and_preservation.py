"""Verified source, preserved 017 output, and the stdlib-only 017 core (design R1, R2)."""

import ast
import hashlib
import shutil
import sys
from pathlib import Path

import pytest

from synthetic.render.__main__ import main
from synthetic.render.build import GOLDEN_017, RenderError, generate

REPO = Path(__file__).resolve().parents[3]
CORE = sorted((REPO / "synthetic").glob("*.py"))


def test_edited_source_file_aborts_and_names_it(source_dir, tmp_path):
    copy = tmp_path / "source"
    shutil.copytree(source_dir, copy)
    edited = copy / "evaluation" / "labels" / "DC03.json"
    edited.write_bytes(edited.read_bytes().replace(b"price_mismatch", b"price_mismatcX"))
    with pytest.raises(RenderError, match="changed evaluation/labels/DC03.json"):
        generate(copy)
    out = tmp_path / "out"
    assert main(["generate", "--source", str(copy), "--out", str(out)]) == 3
    assert not out.exists() or not any(out.iterdir())


def test_extra_or_missing_source_files_abort(source_dir, tmp_path):
    copy = tmp_path / "source"
    shutil.copytree(source_dir, copy)
    (copy / "evaluation" / "labels" / "H01.json").write_text("{}")
    with pytest.raises(RenderError, match="unexpected evaluation/labels/H01.json"):
        generate(copy)


def test_rendering_leaves_017_bytes_and_golden_unchanged(source_dir, files):
    golden = GOLDEN_017.read_bytes()
    before = {p: p.read_bytes() for p in source_dir.rglob("*") if p.is_file()}
    generate(source_dir)
    assert GOLDEN_017.read_bytes() == golden
    assert {p: p.read_bytes() for p in source_dir.rglob("*") if p.is_file()} == before
    expected = __import__("json").loads(golden)["files"]
    assert {p.relative_to(source_dir).as_posix(): hashlib.sha256(d).hexdigest() for p, d in before.items()} == expected


def test_017_core_imports_only_the_standard_library():
    allowed = set(sys.stdlib_module_names) | {"synthetic"}
    for path in CORE:
        tree = ast.parse(path.read_text())
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom) and node.level == 0:
                names = [node.module]
            for name in names:
                top = name.split(".")[0]
                assert top in allowed, f"{path.name} imports {name}"
                assert not name.startswith("synthetic.render"), f"{path.name} imports the renderer"


def test_017_stdlib_check_detects_third_party_import(tmp_path):
    bad = ast.parse("import reportlab\n")
    top = bad.body[0].names[0].name
    assert top not in set(sys.stdlib_module_names) | {"synthetic"}
