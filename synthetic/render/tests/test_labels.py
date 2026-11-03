"""PDF-path labels, controlled-path truths, authored expectations and the ledger (design R8-R10)."""

import copy
import json

import pytest

from synthetic.render import build
from synthetic.render.build import RenderError, pending_entries, semantic

PDF_REAL = [
    "DC01",
    "DC02",
    "DC03",
    "DC04",
    "DC05",
    "DC06",
    "DC07",
    "DC08",
    "DC09",
    "DC10",
    "DC11",
    "DC12",
    "DC13",
    "DC14",
    "DC15",
]


def _citations(value):
    if isinstance(value, dict):
        if "document_key" in value and "text_raw" in value:
            yield value
        for child in value.values():
            yield from _citations(child)
    elif isinstance(value, list):
        for child in value:
            yield from _citations(child)


def _run_documents(plan_map, batch, run):
    return {d["document_key"] for o in plan_map["batches"][batch]["runs"][run]["occurrences"] for d in o["documents"]}


@pytest.mark.parametrize("plan", PDF_REAL)
def test_pdf_real_labels_keep_017_semantics(J, source_labels, plan_map, plan):
    label = J(f"evaluation/labels/pdf_real/{plan}.json")
    assert semantic(label) == semantic({**source_labels[plan], "path": "pdf_real"})
    assert label["provenance_status"] == {"pdf_real": "complete_pdf"}
    allowed = _run_documents(plan_map, plan_map["cases"][plan]["batch"], "pdf")
    for cite in _citations(label):
        assert cite["document_key"] in allowed, (plan, cite)


def test_pdf_real_price_citation(J, plan_map):
    (invoice, po) = J("evaluation/labels/pdf_real/DC03.json")["checks"]["lines"]["1"]["unit_price_vs_po"]["citations"]
    assert invoice["page"] == 1 and invoice["document_key"] == plan_map["cases"]["DC03"]["document_key"]
    assert po["column"] == "unit_price" and po["record_number"] >= 2


def test_dc04_csv_completion_changes_only_the_notice(J, source_labels, plan_map):
    completed = J("evaluation/labels/csv/DC04.json")
    assert semantic(completed) == semantic({**source_labels["DC04"], "path": "csv"})
    before = source_labels["DC04"]["checks"]["lines"]["1"]["unit_price_vs_po"]["citations"]
    after = completed["checks"]["lines"]["1"]["unit_price_vs_po"]["citations"]
    assert after[:-1] == before[:-1] and before[-1]["status"] == "pending_render"
    (e04_csv,) = [e for e in plan_map["messages"]["E04"] if e["run"] == "csv"]
    assert after[-1]["document_key"] == e04_csv["document_key"] and after[-1]["text_raw"] == "$105.00"


def test_dc16_three_truths(J, files, targets, plan_map):
    label = J("evaluation/labels/pdf_controlled/DC16.json")
    injected = J("evaluation/injected.json")["DC16"]
    (record,) = injected["injected"]
    source = targets[plan_map["cases"]["DC16"]["document_key"]]["header"]["po_number"]
    assert label["fields"]["po_number"]["value"] == source["text_raw"] == record["source_target"]["text_raw"]
    assert record["injected_value"] != source["text_raw"]
    assert record["injected_value"] == source["text_raw"].replace("0", "O", 1)
    assert label["fields"]["po_number"]["provenance"] == [source]
    output = J(injected["controlled_output"])
    assert output["fields"]["po_number"] == {"value": record["injected_value"], "page": 1, "bboxes": source["bboxes"]}
    for field, value in output["fields"].items():
        if field != "po_number":
            assert value["value"] == targets[output["document_key"]]["header"][field]["text_raw"]
    assert label["checks"]["invoice"]["po_link"]["code"] == "missing_po"
    assert label["links"]["po"] == {"basis": "not_found", "expected": None}
    assert label["suite"] == "recovery_control" and label["initial_outcome"] == "awaiting_review"


FORBIDDEN_OUTPUT_KEYS = {
    "text_raw",
    "text_normalized",
    "links",
    "candidates",
    "result",
    "issues",
    "outcome",
    "expected",
    "checks",
    "initial_outcome",
}


def _keys(value):
    if isinstance(value, dict):
        for key, child in value.items():
            yield key
            yield from _keys(child)
    elif isinstance(value, list):
        for child in value:
            yield from _keys(child)


def test_controlled_outputs_carry_no_expected_answers(files):
    outputs = [p for p in files if p.startswith("controlled/")]
    assert len(outputs) == 3
    for path in outputs:
        assert not set(_keys(json.loads(files[path]))) & FORBIDDEN_OUTPUT_KEYS, path


def test_dc38_dc39_expectations(J):
    dc38 = J("evaluation/labels/pdf_controlled/DC38.json")
    dc39 = J("evaluation/labels/pdf_controlled/DC39.json")
    db16 = J("evaluation/batches/pdf_controlled/DB16.json")["po_lines"]
    (entry,) = db16.values()
    assert dc38["links"]["lines"]["1"]["candidates"] == [entry["po_line_key"]]
    assert {p["case"]: p["demand_class"] for p in entry["participants"]} == {"DC38": "potential", "DC39": "confirmed"}
    assert entry["receipt_coverage"]["result"] == "unable_to_evaluate"  # AT18
    dc39_part = next(p for p in entry["participants"] if p["case"] == "DC39")
    assert dc39_part["case_results"]["receipt_coverage"]["result"] == "unable_to_evaluate"
    assert all(o["result"] == "pass" for o in dc39["checks"]["invoice"].values())
    assert {dc38["initial_outcome"], dc39["initial_outcome"]} == {"awaiting_review"}
    assert J("evaluation/injected.json")["DC38"]["injected"] == []


def test_controlled_labels_cite_the_printed_document(J, plan_map):
    for plan in ("DC16", "DC38", "DC39"):
        label = J(f"evaluation/labels/pdf_controlled/{plan}.json")
        allowed = _run_documents(plan_map, plan_map["cases"][plan]["batch"], "pdf")
        cites = list(_citations(label))
        assert cites and all(c["document_key"] in allowed for c in cites), plan
        assert label["identity"]["paths"] == ["pdf_controlled"]


def test_omitted_overlay_check_fails(source_dir, monkeypatch, tmp_path):
    overlay = json.loads(build.OVERLAY.read_text())
    broken = copy.deepcopy(overlay)
    broken["batches"]["DB16"]["cases"]["DC39"]["checks"]["lines"]["1"] = {}
    path = tmp_path / "pdf_controlled.json"
    path.write_text(json.dumps(broken))
    monkeypatch.setattr(build, "OVERLAY", path)
    with pytest.raises(Exception, match="DC39"):
        build.generate(source_dir)


def test_overlay_cannot_rewrite_completed_batches(source_dir, monkeypatch, tmp_path):
    overlay = json.loads(build.OVERLAY.read_text())
    overlay["batches"]["DB05"] = overlay["batches"].pop("DB04")
    path = tmp_path / "pdf_controlled.json"
    path.write_text(json.dumps(overlay))
    monkeypatch.setattr(build, "OVERLAY", path)
    with pytest.raises(RenderError, match="already complete"):
        build.generate(source_dir)


def test_ledger_accounts_for_every_pending_entry(J, source_dir):
    ledger = J("evaluation/ledger.json")["entries"]
    fresh = set()
    for kind in ("labels", "batches"):
        for path in (source_dir / "evaluation" / kind).glob("*.json"):
            for pointer, _ in pending_entries(json.loads(path.read_text())):
                fresh.add((f"evaluation/{kind}/{path.name}", pointer))
    assert {(e["source"], e["pointer"]) for e in ledger} == fresh and len(ledger) == len(fresh) == 84
    assert {e["resolution"] for e in ledger} == {"completed", "absent"}
    absent = sorted(e["pointer"] for e in ledger if e["resolution"] == "absent")
    assert absent == ["/fields/lines/1/po_line_number/provenance", "/fields/po_number/provenance"]


def test_step_evidence(J, plan_map):
    steps = J("evaluation/step-evidence.json")
    assert steps["AS04"]["ingested_at"] == "initial" and steps["AS12"]["ingested_at"] == "AS10"
    (as04,) = steps["AS04"]["evidence"]
    assert as04["text_raw"].startswith("Procurement authorizes a unit price of $105.00")
    (as05,) = steps["AS05"]["evidence"]
    assert as05["text_raw"] != steps["AS05"]["corrects_injected_value"]
