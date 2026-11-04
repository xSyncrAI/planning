"""Rendering v0.2 through its verified source, and the dataset selection commands."""

import json
import subprocess
import sys

import pytest

from synthetic import datasets
from synthetic.adversarial.tests.support import REPO, VERSION, build, labels
from synthetic.build import Generator, load_catalogue
from synthetic.build import write_tree as write_017
from synthetic.render.__main__ import semantic_problems, verify
from synthetic.render.build import RenderError, generate, write_tree
from synthetic.render.build import semantic as semantic_view
from synthetic.render.v02 import profile


@pytest.fixture(scope="module")
def source(tmp_path_factory, files):
    out = tmp_path_factory.mktemp("v02") / "development"
    write_017(files, out)
    return out


@pytest.fixture(scope="module")
def committed(source):
    return generate(source, profile())


@pytest.fixture(scope="module")
def out(committed, tmp_path_factory):
    path = tmp_path_factory.mktemp("v02render") / "development-render"
    write_tree(committed, path)
    return path


def run(*args):
    return subprocess.run([sys.executable, *args], cwd=REPO, capture_output=True, text=True)


def test_inventory_counts(committed):
    counts = json.loads(committed["render-dataset.json"])["counts"]
    assert counts["invoice_pdfs"] == 10
    assert counts["eml_messages"] == 9
    assert counts["txt"] == 1
    assert counts["supporting_pdfs"] == 0
    assert counts["pdf_real_labels"] == 10
    assert counts["pdf_controlled_labels"] == 0


def test_metadata_records_the_verified_dataset(committed):
    metadata = json.loads(committed["render-dataset.json"])
    assert metadata["dataset_version"] == VERSION and metadata["split"] == "development"
    assert metadata["overlay_sha256"] is None
    assert "E04" not in json.dumps(metadata["conventions"])


def test_semantic_checks_pass(committed):
    assert semantic_problems(committed) == []


def test_verify_passes_against_the_committed_golden(out):
    defects, drift = verify(out, datasets.render_golden_path(VERSION))
    assert defects == []
    assert drift == [] or all(p.endswith((".pdf", ".json")) for p in drift)


def test_edited_render_file_is_named(out, tmp_path, committed):
    target = tmp_path / "edited"
    write_tree(committed, target)
    path = next(p for p in sorted(target.rglob("*.eml")))
    path.write_bytes(path.read_bytes() + b"x")
    defects, _ = verify(target, datasets.render_golden_path(VERSION))
    assert any(path.name in d for d in defects)


def test_duplicate_pair_pdfs_differ(committed):
    plan_map = json.loads(committed["evaluation/plan-map.json"])

    def pdf(plan):
        entry = plan_map["cases"][plan]
        token = plan_map["batches"]["DB24"]["token"]
        return committed[f"runtime/{token}/{entry['occurrence_key']}/invoice.pdf"]

    assert pdf("DC79") != pdf("DC80")
    assert pdf("DC83") != pdf("DC84")


def test_two_path_batch_ingests_email_in_both_runs_and_txt_in_csv_only(committed):
    runs = json.loads(committed["evaluation/plan-map.json"])["messages"]
    for message in ("E90A", "E90B", "E91", "E92", "E93"):
        assert sorted(e["run"] for e in runs[message]) == ["csv", "pdf"], message
    for message in ("E70", "E71", "E85", "E94", "F02"):
        assert [e["run"] for e in runs[message]] == ["csv"], message


def test_each_citation_resolves_to_its_own_message_span(committed):
    runs = json.loads(committed["evaluation/plan-map.json"])["messages"]
    targets = json.loads(committed["evaluation/targets.json"])["documents"]

    def spans(message, run):
        entry = next(e for e in runs[message] if e["run"] == run)
        return targets[entry["document_key"]]["spans"]

    expected = {
        "DC90": ["E90A", "E90B"],
        "DC91": ["E91"],
        "DC92": ["E92"],
    }
    for plan, wanted in expected.items():
        for run, path in (
            ("csv", f"evaluation/labels/csv/{plan}.json"),
            ("pdf", f"evaluation/labels/pdf_real/{plan}.json"),
        ):
            citations = json.loads(committed[path])["checks"]["lines"]["1"]["unit_price_vs_po"]["citations"]
            for message in wanted:
                assert spans(message, run)[0] in citations, (plan, message, run)
    assert "$215.00" in json.dumps(spans("E90A", "csv")) and "$199.00" in json.dumps(spans("E90B", "csv"))
    identity = json.loads(committed["evaluation/labels/csv/DC85.json"])["checks"]["invoice"]["supplier_identity"]
    assert spans("E85", "csv")[0] in identity["citations"]
    assert (
        "citations"
        not in json.loads(committed["evaluation/labels/pdf_real/DC93.json"])["checks"]["invoice"]["supplier_identity"]
    )


def test_internal_looking_sender_has_a_from_target(committed, files):
    runs = json.loads(committed["evaluation/plan-map.json"])["messages"]
    targets = json.loads(committed["evaluation/targets.json"])["documents"]
    entry = next(e for e in runs["E92"] if e["run"] == "csv")
    assert targets[entry["document_key"]]["headers"]["From"]["text_raw"].endswith("@owner-org.example")


def test_pdf_labels_preserve_structured_semantics(committed, files):
    structured = labels(files)
    for plan in [f"DC{n}" for n in (79, 80, 81, 82, 83, 84, 90, 91, 92, 93)]:
        pdf = json.loads(committed[f"evaluation/labels/pdf_real/{plan}.json"])
        assert semantic_view(pdf) == semantic_view({**structured[plan], "path": "pdf_real"}), plan


def test_step_evidence_names_internal_messages(committed):
    evidence = json.loads(committed["evaluation/step-evidence.json"])
    assert set(evidence) == {"AS19", "AS20"}
    assert "authorizes" in evidence["AS19"]["evidence"][0]["text_raw"]


def test_v01_source_is_refused_under_v02(tmp_path):
    source = tmp_path / "v01"
    write_017(Generator(load_catalogue()).generate(), source)
    with pytest.raises(RenderError, match="does not verify"):
        generate(source, profile())


def test_v02_source_is_refused_under_v01(source):
    with pytest.raises(RenderError, match="does not verify"):
        generate(source)


def test_edited_v02_source_is_refused(tmp_path, files):
    source = tmp_path / "edited"
    write_017(files, source)
    (source / "evaluation/assertions.json").write_text("{}")
    with pytest.raises(RenderError, match="evaluation/assertions.json"):
        generate(source, profile())


def test_render_refuses_a_v02_catalogue_with_a_wrong_split(tmp_path, cat):
    _, files = build(cat)
    value = json.loads(files["dataset.json"])
    value["split"] = "held_out"
    files = {**files, "dataset.json": json.dumps(value).encode()}
    source = tmp_path / "wrong"
    write_017(files, source)
    with pytest.raises(RenderError):
        generate(source, profile())


# ----- commands ------------------------------------------------------------------------------------------
def test_generator_default_stays_v01(tmp_path):
    out = tmp_path / "default"
    assert run("-m", "synthetic", "generate", "--out", str(out)).returncode == 0
    assert json.loads((out / "dataset.json").read_text())["dataset_version"] == "v0.1"
    assert run("-m", "synthetic", "verify", "--out", str(out)).returncode == 0


def test_generator_v02_round_trip_and_edit_is_named(tmp_path):
    out = tmp_path / "v02"
    assert run("-m", "synthetic", "generate", "--dataset", "v0.2", "--out", str(out)).returncode == 0
    assert run("-m", "synthetic", "verify", "--dataset", "v0.2", "--out", str(out)).returncode == 0
    (out / "evaluation/assertions.json").write_text("{}")
    result = run("-m", "synthetic", "verify", "--dataset", "v0.2", "--out", str(out))
    assert result.returncode != 0 and "evaluation/assertions.json" in result.stderr


@pytest.mark.parametrize("value", ["v0.1-heldout-1", "held_out", "v0.3"])
@pytest.mark.parametrize("module", ["synthetic", "synthetic.render"])
def test_unknown_dataset_exits_non_zero_without_writing(module, value, tmp_path):
    out = tmp_path / "never"
    result = run("-m", module, "generate", "--dataset", value, "--out", str(out))
    assert result.returncode != 0 and not out.exists()


def test_non_empty_target_is_refused(tmp_path):
    out = tmp_path / "full"
    out.mkdir()
    (out / "x").write_text("x")
    result = run("-m", "synthetic", "generate", "--dataset", "v0.2", "--out", str(out))
    assert result.returncode != 0 and sorted(p.name for p in out.iterdir()) == ["x"]


@pytest.mark.parametrize("module", ["synthetic", "synthetic.render"])
def test_commands_offer_no_held_out_or_seed_option(module):
    for command in ("generate", "describe"):
        text = run("-m", module, command, "--help").stdout
        assert "--seed" not in text and "held" not in text and "--split" not in text


def test_describe_v02_prints_no_labels():
    result = run("-m", "synthetic", "describe", "--dataset", "v0.2")
    summary = json.loads(result.stdout)
    assert summary["dataset_version"] == "v0.2"
    assert summary["counts"]["cases"] == 30
    assert "labels" not in result.stdout
