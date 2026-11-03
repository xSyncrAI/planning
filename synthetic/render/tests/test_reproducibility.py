"""Tiered reproducibility, toolchain fingerprint and drift versus defects (design R13)."""

import json
import os
import shutil
import subprocess
import sys

from synthetic.render.__main__ import GOLDEN, read_tree, verify
from synthetic.render.build import generate, tier
from synthetic.render.tests.conftest import REPO


def test_rerun_is_byte_identical(files, source_dir):
    assert generate(source_dir) == files


def test_time_zone_and_locale_do_not_matter(files, source_dir, tmp_path):
    env = dict(os.environ, TZ="Pacific/Kiritimati", LC_ALL="C", LANG="C", PYTHONHASHSEED="777")
    out = tmp_path / "out"
    subprocess.run(
        [sys.executable, "-m", "synthetic.render", "generate", "--source", str(source_dir), "--out", str(out)],
        cwd=REPO,
        env=env,
        check=True,
        capture_output=True,
    )
    assert read_tree(out) == files


def test_matches_golden_on_the_recorded_toolchain(out):
    assert verify(out) == ([], [])


def test_toolchain_record(J):
    chain = J("toolchain.json")
    assert chain["python"].startswith("3.13.")
    assert chain["packages"]["reportlab"] == "4.4.10" and chain["packages"]["pdfplumber"] == "0.11.10"
    assert set(chain["packages"]) >= {"pdfminer.six", "pypdfium2", "pillow"}
    assert chain["fonts"]["Helvetica"].startswith("PDF standard 14") and len(chain["fonts"]["metrics_sha256"]) == 64


def test_tiers(files):
    tier2 = {p for p, d in files.items() if tier(p, d) == 2}
    assert {p for p in tier2 if p.endswith(".pdf")} == {p for p in files if p.endswith(".pdf")}
    assert "toolchain.json" in tier2 and not any(p.startswith("evaluation/") for p in tier2)
    assert not any(p.startswith("controlled/") or p.endswith((".eml", ".txt", ".csv")) for p in tier2)


def _golden_copy(tmp_path, change):
    golden = json.loads(GOLDEN.read_text())
    change(golden)
    path = tmp_path / "golden.json"
    path.write_text(json.dumps(golden))
    return path


def _foreign(golden):
    golden["fingerprint"]["reportlab"] = "9.9.9"
    golden["tier2"] = {p: "0" * 64 for p in golden["tier2"]}


def test_foreign_toolchain_reports_drift_not_defects(out, tmp_path):
    defects, drift = verify(out, _golden_copy(tmp_path, _foreign))
    assert defects == []
    assert set(drift) == set(json.loads(GOLDEN.read_text())["tier2"])


def _broken_copy(out, tmp_path, files, plan_map):
    copy = tmp_path / "broken"
    shutil.copytree(out, copy)
    case = plan_map["cases"]["DC01"]
    key = case["document_key"]
    (path,) = [p for p in copy.rglob("invoice.pdf") if p.parent.name == case["occurrence_key"]]
    data = path.read_bytes()
    number = json.loads(files["evaluation/targets.json"])["documents"][key]["header"]["invoice_number"]["text_raw"]
    path.write_bytes(data.replace(number.encode(), number[:-1].encode() + b"X"))
    return copy


def test_content_defect_is_not_drift(out, tmp_path, files, plan_map):
    broken = _broken_copy(out, tmp_path, files, plan_map)
    defects, _ = verify(broken)
    assert any(d.startswith("changed ") and d.endswith("invoice.pdf") for d in defects)
    assert any("invoice_number" in d for d in defects)
    defects, drift = verify(broken, _golden_copy(tmp_path, _foreign))
    assert any("invoice_number" in d for d in defects), "a content defect must surface on a foreign toolchain too"
    assert drift


def test_altered_tier1_file_is_a_defect(out, tmp_path):
    copy = tmp_path / "tier1"
    shutil.copytree(out, copy)
    label = copy / "evaluation" / "labels" / "pdf_real" / "DC03.json"
    label.write_text(label.read_text().replace("price_mismatch", "price_mismatcX"))
    defects, _ = verify(copy, _golden_copy(tmp_path, _foreign))
    assert "changed evaluation/labels/pdf_real/DC03.json" in defects
