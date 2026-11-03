"""Citation validation, text layer, raster checks, leakage and handoff completeness (R11, R12, R14)."""

import copy
import json

import pytest

from synthetic.render.checks import (
    leak_problems,
    pdf_problems,
    raster_problems,
    run_backend_citations,
)
from synthetic.render.documents import pdf_bytes
from synthetic.render.layout import supporting_placements

LABEL_DIRS = ("evaluation/labels/", "evaluation/batches/")


def _documents(files, source_dir, plan_map):
    """document_key -> bytes for every CSV/EML document a label can cite (017 tree and render tree)."""
    docs = {}
    for ingestion in source_dir.glob("runtime/*/ingestion.json"):
        token = ingestion.parent.name
        for occ in json.loads(ingestion.read_text())["occurrences"]:
            for f in occ["files"]:
                docs[f["document_key"]] = (
                    source_dir / f"runtime/{token}/{occ['occurrence_key']}/{f['file_name']}"
                ).read_bytes()
    for batch in plan_map["batches"].values():
        for run in batch["runs"].values():
            for occ in run["occurrences"]:
                for d in occ["documents"]:
                    docs[d["document_key"]] = files[
                        f"runtime/{batch['token']}/{occ['occurrence_key']}/{d['file_name']}"
                    ]
    return docs


def _all_targets(files):
    found = []

    def walk(value, where):
        if isinstance(value, dict):
            if "document_key" in value and "text_raw" in value:
                found.append((where, value))
                return
            for key, child in value.items():
                walk(child, f"{where}.{key}")
        elif isinstance(value, list):
            for index, child in enumerate(value):
                walk(child, f"{where}[{index}]")

    for path, data in files.items():
        if path.startswith(LABEL_DIRS) or path in (
            "evaluation/targets.json",
            "evaluation/step-evidence.json",
            "evaluation/injected.json",
        ):
            walk(json.loads(data), path)
    return found


def _case(name, target, docs):
    data = docs[target["document_key"]]
    if "record_number" in target:
        return {
            "name": name,
            "source": {"kind": "csv", "text": data.decode("utf-8")},
            "location": {"kind": "csv", "record": target["record_number"], "column": target["column"]},
            "text_raw": target["text_raw"],
            "expected": "supported",
        }
    if "page" in target:
        return {
            "name": name,
            "location": {"kind": "pdf", "page": target["page"], "bboxes": target["bboxes"]},
            "text_raw": target["text_raw"],
            "text_normalized": target["text_normalized"],
        }
    head, _, body = data.decode("ascii").partition("\r\n\r\n")
    headers = [line.split(": ", 1) for line in head.split("\r\n")]
    source = {"kind": "eml", "headers": headers, "body": body}
    if "header" in target:
        value = dict(headers)[target["header"]]
        location = {"kind": "eml", "part": "header", "header_name": target["header"], "start": 0, "end": len(value)}
    else:
        location = {
            "kind": "eml",
            "part": "body",
            "header_name": None,
            "start": target["char_start"],
            "end": target["char_end"],
        }
    return {"name": name, "source": source, "location": location, "text_raw": target["text_raw"]}


@pytest.fixture(scope="module")
def citation_cases(files, source_dir, plan_map):
    docs = _documents(files, source_dir, plan_map)
    return [_case(f"{i}:{where}", target, docs) for i, (where, target) in enumerate(_all_targets(files))]


def test_every_target_resolves_under_2_0_0_semantics(citation_cases):
    outcomes = run_backend_citations(citation_cases)
    kinds = {c["location"]["kind"] for c in citation_cases}
    assert kinds == {"csv", "pdf", "eml"} and len(citation_cases) == 901  # 806 PDF, 68 CSV, 27 EML
    bad = {name: outcome for name, outcome in outcomes.items() if outcome not in ("supported", "valid_pdf_location")}
    assert bad == {}


def test_corrupted_target_is_named(citation_cases):
    csv_case = copy.deepcopy(next(c for c in citation_cases if c["location"]["kind"] == "csv"))
    eml_case = copy.deepcopy(next(c for c in citation_cases if c["location"].get("part") == "body"))
    csv_case["text_raw"] += "X"
    eml_case["location"]["start"] += 1
    eml_case["location"]["end"] += 1
    outcomes = run_backend_citations([csv_case, eml_case])
    assert outcomes == {csv_case["name"]: "text_mismatch", eml_case["name"]: "text_mismatch"}


def _pdf(files, locate, targets, plan_map, plan):
    document_key = plan_map["cases"][plan]["document_key"]
    return files[locate[document_key]], targets[document_key]


def test_shifted_box_fails_text_layer_check(files, locate, targets, plan_map):
    data, document = _pdf(files, locate, targets, plan_map, "DC01")
    assert pdf_problems(data, document, "Invoice") == []
    moved = copy.deepcopy(document)
    box = moved["header"]["invoice_number"]["bboxes"][0]
    moved["header"]["invoice_number"]["bboxes"][0] = [box[0] + 2, box[1], box[2] + 2, box[3]]
    assert any("invoice_number" in p for p in pdf_problems(data, moved, "Invoice"))


def test_printed_omitted_label_fails(files, locate, targets, plan_map):
    data, document = _pdf(files, locate, targets, plan_map, "DC01")
    claimed = copy.deepcopy(document)
    claimed["header"]["po_number"] = "absent"
    assert any("PO Number:" in p for p in pdf_problems(data, claimed, "Invoice"))


def test_raster_checks_pass_for_every_pdf(files, locate, targets):
    for key, document in targets.items():
        if document["kind"] == "pdf":
            assert raster_problems(files[locate[key]], document) == [], key


def test_undrawn_value_fails_raster_check(files, locate, targets, plan_map):
    data, document = _pdf(files, locate, targets, plan_map, "DC01")
    blank = copy.deepcopy(document)
    blank["header"]["invoice_number"]["bboxes"][0] = [300.0, 600.0, 340.0, 610.0]
    assert any("no ink" in p for p in raster_problems(data, blank))


def test_runtime_and_controlled_trees_do_not_leak(files, source_dir):
    from synthetic.build import load_catalogue

    catalogue = load_catalogue()
    forbidden = [catalogue["seed"]["seed_hex"], json.loads(files["render-dataset.json"])["source"]["seed_id"]]
    scanned = 0
    for path, data in files.items():
        if path.startswith(("runtime/", "controlled/")):
            assert leak_problems(path, data, forbidden) == [], path
            scanned += 1
    assert scanned == 58  # 41 runtime documents and plans + 14 plans/CSV copies + 3 controlled outputs


def test_planted_plan_id_is_detected():
    data = pdf_bytes(supporting_placements("Supporting document."), "DC16")
    assert leak_problems("x.pdf", data)


HANDOFF_TESTS = {
    "Render each invoice_pdf document with its layout": "test_documents.py::test_every_pdf_conforms",
    "Omit fields absent from a document": "test_documents.py::test_omitted_header_fields_are_absent",
    "Documents marked identical_to": "test_documents.py::test_duplicate_pair_bytes_equal_keys_distinct",
    "controlled_extraction entries": "test_labels.py::test_controlled_outputs_carry_no_expected_answers",
    "Render eml messages": "test_documents.py::test_eml_messages",
    "Report PDF page and box targets": "test_labels.py::test_ledger_accounts_for_every_pending_entry",
    "Never submit render files": "test_verification.py::test_runtime_and_controlled_trees_do_not_leak",
}
DOWNSTREAM_TESTS = {
    "pdf_provenance": "test_labels.py::test_pdf_real_labels_keep_017_semantics",
    "email_offsets": "test_verification.py::test_every_target_resolves_under_2_0_0_semantics",
    "pdf_only_cases": "test_labels.py::test_dc38_dc39_expectations",
}


def test_handoff_completeness(source_dir):
    import importlib
    from pathlib import Path

    handoff = json.loads((source_dir / "handoff-018.json").read_text())
    assert handoff["owner"] == "xSyncrAI-018"
    for requirement in handoff["requirements"]:
        matches = [k for k in HANDOFF_TESTS if requirement.startswith(k)]
        assert len(matches) == 1, f"unmapped handoff requirement: {requirement}"
    downstream = json.loads((source_dir / "dataset.json").read_text())["downstream"]
    ours = {k for k, v in downstream.items() if "xSyncrAI-018" in v}
    assert ours == set(DOWNSTREAM_TESTS)
    for reference in list(HANDOFF_TESTS.values()) + list(DOWNSTREAM_TESTS.values()):
        module, test = reference.split("::")
        loaded = importlib.import_module(f"synthetic.render.tests.{Path(module).stem}")
        assert callable(getattr(loaded, test)), reference
