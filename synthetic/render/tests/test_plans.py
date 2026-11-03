"""Ingestion plans, keys and document roles (design R3, R4)."""

import hashlib
import json

import pytest


def _occurrences(plan_map, batch, run):
    return plan_map["batches"][batch]["runs"][run]["occurrences"]


def test_supplemented_csv_plans_keep_017_entries_in_order(files, plan_map, source_dir):
    for batch in ("DB1", "DB20"):
        token = plan_map["batches"][batch]["token"]
        original = json.loads((source_dir / f"runtime/{token}/ingestion.json").read_text())["occurrences"]
        supplemented = json.loads(files[f"runtime/{token}/plans/csv.json"])["occurrences"]
        assert [o["occurrence_key"] for o in supplemented] == [o["occurrence_key"] for o in original]
        for old, new in zip(original, supplemented, strict=True):
            assert new["files"][: len(old["files"])] == old["files"]
            assert new["deferred"] == old["deferred"]
        assert (source_dir / f"runtime/{token}/ingestion.json").exists()


def test_evidence_joins_existing_ingestions(plan_map):
    initial, as10 = _occurrences(plan_map, "DB1", "csv")
    assert initial["introduced_by"] is None and as10["introduced_by"] == "AS10"
    assert [d.get("message") for d in initial["documents"][4:]] == ["E04", "E10"]
    assert [d["file_name"] for d in as10["documents"]] == ["invoices.csv", "document.pdf"]
    assert as10["documents"][1]["message"] == "D69"
    (db20,) = _occurrences(plan_map, "DB20", "csv")
    assert db20["documents"][-1]["message"] == "F01" and db20["introduced_by"] is None
    introduced = {
        o["introduced_by"] for b in plan_map["batches"].values() for r in b["runs"].values() for o in r["occurrences"]
    }
    assert "AS04" not in introduced and "AS12" not in introduced


def test_pdf_runs(plan_map, files, source_dir):
    db1 = _occurrences(plan_map, "DB1", "pdf")
    assert [d["file_name"] for d in db1[0]["documents"]] == [
        "suppliers.csv",
        "purchase_orders.csv",
        "receipts.csv",
        "message-1.eml",
        "message-2.eml",
    ]
    assert len(db1) == 14 and all(len(o["documents"]) == 1 for o in db1[1:])
    token = plan_map["batches"]["DB1"]["token"]
    initial = json.loads((source_dir / "evaluation/plan-map.json").read_text())["batches"]["DB1"]["occurrences"]["O1"]
    for doc in db1[0]["documents"][:3]:
        copied = files[f"runtime/{token}/{db1[0]['occurrence_key']}/{doc['file_name']}"]
        assert copied == (source_dir / f"runtime/{token}/{initial['occurrence_key']}/{doc['file_name']}").read_bytes()
    assert not any(d["file_name"] == "invoices.csv" for o in db1 for d in o["documents"])
    for batch in ("DB4", "DB16"):
        first = _occurrences(plan_map, batch, "pdf")[0]
        assert first["source"] == "017" and plan_map["batches"][batch]["runs"]["pdf"]["path"] == "pdf_controlled"


def test_plan_entries_match_files(files, plan_map):
    for batch in plan_map["batches"].values():
        for name in batch["runs"]:
            plan = json.loads(files[f"runtime/{batch['token']}/plans/{name}.json"])
            for occ in plan["occurrences"]:
                for entry in occ["files"]:
                    data = files[f"runtime/{batch['token']}/{occ['occurrence_key']}/{entry['file_name']}"]
                    assert (entry["bytes"], entry["sha256"]) == (len(data), hashlib.sha256(data).hexdigest())


def test_controlled_outputs_stay_out_of_real_provider_plans(files, plan_map, J):
    injected = J("evaluation/injected.json")
    controlled_keys = {v["document_key"] for v in injected.values()}
    for batch in plan_map["batches"].values():
        run = batch["runs"].get("pdf")
        if run and run["path"] == "pdf_real":
            plan = files[f"runtime/{batch['token']}/plans/pdf.json"]
            assert not any(k.encode() in plan for k in controlled_keys)
    assert all(p.startswith("controlled/") for p in (v["controlled_output"] for v in injected.values()))


def test_roles_and_expected_cases(plan_map):
    roles = {}
    for batch in plan_map["batches"].values():
        for run in batch["runs"].values():
            for occ in run["occurrences"]:
                for doc in occ["documents"]:
                    roles.setdefault(doc["role"], []).append(doc)
    assert set(roles) == {
        "reference_data",
        "invoice_records",
        "invoice_document",
        "email_evidence",
        "supporting_evidence",
        "unsupported_control",
    }
    assert all(d["expected_invoice_cases"] == 1 for d in roles["invoice_document"])
    for role in ("email_evidence", "supporting_evidence", "unsupported_control"):
        assert all(d["expected_invoice_cases"] == 0 for d in roles[role])


def test_intake_handoff_names_no_documents(J, plan_map):
    handoff = J("handoff-intake.json")
    text = json.dumps(handoff)
    keys = [
        d["document_key"]
        for b in plan_map["batches"].values()
        for r in b["runs"].values()
        for o in r["occurrences"]
        for d in o["documents"]
    ]
    assert not any(k in text for k in keys)
    assert any("must not become additional invoice cases" in r for r in handoff["requirements"])


def test_new_keys_are_opaque_and_unique(J, source_dir):
    registry = json.loads((source_dir / "evaluation/registry.json").read_text())
    keys = J("evaluation/registry.json")["render_keys"]
    existing = set(registry["occurrence_key"]) | set(registry["document_key"])
    assert keys and len(keys) == len(set(keys)) and not set(keys) & existing
    for key in keys:
        assert 1 <= len(key) <= 256 and "\x00" not in key and key.isalnum() and key == key.lower()


@pytest.mark.parametrize("batch", ["DB1", "DB2", "DB3", "DB4", "DB16"])
def test_each_invoice_pdf_is_its_own_occurrence(plan_map, batch):
    occurrences = _occurrences(plan_map, batch, "pdf")[1:]
    assert all([d["role"] for d in o["documents"]] == ["invoice_document"] for o in occurrences)
