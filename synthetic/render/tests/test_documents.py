"""Inventory, PDF construction, omissions, the duplicate pair, EML, TXT and the supporting PDF."""

import email
import email.policy
import json

import pytest

from synthetic.render.__main__ import semantic_problems
from synthetic.render.documents import DocumentError, eml_bytes
from synthetic.render.layout import LayoutError, Placement, invoice_placements


def test_inventory(files, plan_map, source_dir):
    counts = json.loads(files["render-dataset.json"])["counts"]
    assert counts["invoice_pdfs"] == 18 and counts["supporting_pdfs"] == 1 and counts["txt"] == 1
    assert counts["eml_messages"] == 2 and counts["eml_files"] == 4  # each message in the CSV and PDF runs
    paths = [c["path"] for c in plan_map["cases"].values()]
    assert paths.count("pdf_real") == 15 and paths.count("pdf_controlled") == 3
    assert sorted(plan_map["messages"]) == ["D69", "E04", "E10", "F01"]
    rendered_refs = {
        d["document_key"]
        for b in plan_map["batches"].values()
        for r in b["runs"].values()
        for o in r["occurrences"]
        for d in o["documents"]
    }
    for render in source_dir.glob("render/*/documents.json"):
        sources = json.loads(render.read_text())
        for item in sources["documents"] + sources["messages"]:
            assert item["render_ref"] in rendered_refs, item["render_ref"]


def test_every_pdf_conforms(files):
    assert semantic_problems(files) == []


def test_layout_labels_and_two_line_invoice(targets, plan_map):
    dc13 = targets[plan_map["cases"]["DC13"]["document_key"]]
    assert dc13["layout"] == "P1" and len(dc13["lines"]) == 2
    assert all(v != "absent" for line in dc13["lines"] for v in line.values())
    p2 = invoice_placements(
        {
            "layout": "P2",
            "header": {"invoice_number": "INV-1", "po_number": "PO-1", "supplier_id": "SUP-1"},
            "lines": [{"line_number": "1"}],
        },
        {},
    )
    texts = [p.text for p in p2]
    assert {"Bill #", "Purchase Order Ref", "Vendor Code"} <= set(texts)
    columns = [p.text for p in p2 if p.font == "Helvetica-Bold" and p.size == 9]
    assert columns == ["No.", "Item", "Description", "Qty", "Unit", "Price", "PO Line", "Total"]


@pytest.mark.parametrize("plan,field", [("DC38", "po_number"), ("DC14", "po_number"), ("DC15", "supplier_id")])
def test_omitted_header_fields_are_absent(targets, plan_map, plan, field):
    assert targets[plan_map["cases"][plan]["document_key"]]["header"][field] == "absent"


def test_omitted_line_quantity_is_absent(targets, plan_map, J):
    assert targets[plan_map["cases"]["DC06"]["document_key"]]["lines"][0]["quantity"] == "absent"
    label = J("evaluation/labels/pdf_real/DC06.json")["fields"]["lines"]["1"]["quantity"]
    assert (label["value"], label["provenance"]) == ("unknown", "absent")
    dc38 = J("evaluation/labels/pdf_controlled/DC38.json")["fields"]["po_number"]
    assert (dc38["value"], dc38["provenance"]) == ("unknown", "absent")


def test_duplicate_pair_bytes_equal_keys_distinct(files, plan_map, locate):
    a, b = plan_map["cases"]["DC08"], plan_map["cases"]["DC09"]
    assert files[locate[a["document_key"]]] == files[locate[b["document_key"]]]
    assert a["occurrence_key"] != b["occurrence_key"] and a["document_key"] != b["document_key"]


def test_eml_messages(files, plan_map, locate, source_dir):
    sources = {}
    for render in source_dir.glob("render/*/documents.json"):
        for message in json.loads(render.read_text())["messages"]:
            sources[message["render_ref"]] = message
    meta = json.loads((source_dir / "evaluation/plan-map.json").read_text())["messages"]
    by_id = {v["message"]: sources[k] for k, v in meta.items()}
    for mid in ("E04", "E10"):
        for entry in plan_map["messages"][mid]:
            data = files[locate[entry["document_key"]]]
            assert b"\r\n" in data and b"\n" not in data.replace(b"\r\n", b"")
            parsed = email.message_from_bytes(data, policy=email.policy.default)
            source = by_id[mid]
            for name, value in source["headers"].items():
                assert parsed.get_all(name) == [value], (mid, name)
            assert parsed.get_content_type() == "text/plain" and not parsed.is_multipart()
            assert parsed.get_content_charset() == "utf-8"
            assert parsed.get_content().replace("\r\n", "\n") == source["body"] + "\n"


def test_eml_refuses_folding_and_non_ascii():
    message = {"headers": {h: "x" for h in ("From", "To", "Date", "Subject", "Message-ID")}, "body": "ok"}
    with pytest.raises(DocumentError):
        eml_bytes({**message, "body": "café"})
    with pytest.raises(DocumentError):
        eml_bytes({**message, "headers": {**message["headers"], "Subject": "x" * 90}})


def test_fc01_is_an_unsupported_control_without_targets(files, plan_map, targets, locate, J):
    (entry,) = plan_map["messages"]["F01"]
    data = files[locate[entry["document_key"]]]
    assert data.decode("utf-8").startswith("From: ") and data.endswith(b"\n")
    assert entry["document_key"] not in targets
    doc = next(
        d
        for b in plan_map["batches"].values()
        for r in b["runs"].values()
        for o in r["occurrences"]
        for d in o["documents"]
        if d["document_key"] == entry["document_key"]
    )
    assert doc["role"] == "unsupported_control" and doc["expected_invoice_cases"] == 0
    assert entry["document_key"] not in json.dumps(J("evaluation/step-evidence.json"))


def test_supporting_pdf_shows_corrected_number_once(targets, plan_map, source_dir):
    (entry,) = plan_map["messages"]["D69"]
    (target,) = targets[entry["document_key"]]["evidence"]
    corrected = json.loads((source_dir / "evaluation/registry.json").read_text())["corrected_invoice_number"]
    assert target["text_raw"] == corrected[0] and target["page"] == 1


def test_overflow_and_unsupported_characters_fail():
    with pytest.raises(LayoutError, match="overflows"):
        Placement("X" * 40, "Helvetica", 9, 54, 300, region=(54, 86))
    with pytest.raises(LayoutError, match="unsupported character"):
        Placement("Café", "Helvetica", 9, 54, 300)
