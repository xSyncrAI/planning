import asyncio
import io
import json
import subprocess
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.contracts.matching import Confirmation, MatchingRequest, Suggestions
from src.matching_worker import read_request
from src.workflows.business_budget import Budget, ProcessingFailure, TransientError
from src.workflows.matching import MatchingRunner, validate_result
from src.workflows.matching_links import suggestion_input
from tests.extraction.helpers import HEADER, LINE, uid
from tests.matching.helpers import PO, RECEIPT, SUPPLIER, make_request

ROOT = Path(__file__).resolve().parents[2]


def run(req):
    return MatchingRunner()(req)


def test_exact_and_zero_calls():
    result = run(make_request())
    assert all(link.confirmed for link in result.links)
    assert result.candidates[0].complete
    assert result.receipts[0].usable
    assert result.receipt_context_complete
    assert (
        not result.blockers and not result.attempts and not result.production_eligible
    )


@pytest.mark.parametrize(
    "field,val",
    [
        ("supplier_id", "sup-1"),
        ("supplier_id", " SUP-1"),
        ("po_number", "po-1"),
        ("po_number", "PO-99"),
        ("item_code", "ITM-2"),
        ("po_line_number", "999"),
    ],
)
def test_no_identity_repair(field, val):
    result = run(make_request(invoice=[{**HEADER, **LINE, field: val}]))
    assert not all(link.confirmed for link in result.links)
    assert result.blockers


def test_unique_item_and_unit_independent():
    result = run(
        make_request(invoice=[{**HEADER, **LINE, "po_line_number": "", "unit": "BOX"}])
    )
    assert all(link.confirmed for link in result.links)
    assert result.blockers  # unsupported unit stays available to downstream rules


def test_ambiguous_item_does_not_confirm():
    result = run(
        make_request(
            invoice=[{**HEADER, **LINE, "po_line_number": ""}],
            pos=[PO, {**PO, "po_line_number": "2"}],
        )
    )
    assert not result.links[-1].confirmed
    assert (
        len(result.candidates[0].candidate_ids) == 2 and result.candidates[0].complete
    )


def test_trustworthy_empty_vs_unknown():
    empty = run(
        make_request(
            invoice=[
                {
                    **HEADER,
                    **LINE,
                    "po_number": "",
                    "po_line_number": "",
                    "item_code": "OTHER",
                }
            ]
        )
    )
    assert empty.candidates[0].complete and not empty.candidates[0].candidate_ids
    unknown = run(make_request(invoice=[{**HEADER, **LINE, "supplier_id": ""}]))
    assert (
        not unknown.candidates[0].complete
        and unknown.candidates[0].uncertainty_scope == "batch"
    )


def test_incomplete_snapshot():
    req = make_request()
    req = req.model_copy(
        update={"context": req.context.model_copy(update={"purchase_orders": False})}
    )
    assert not run(req).candidates[0].complete


@pytest.mark.parametrize("kind", ["supplier", "po", "receipt"])
def test_identical_repeats_deduplicated(kind):
    kwargs = {
        dict(supplier="suppliers", po="pos", receipt="receipts")[kind]: [
            dict(supplier=SUPPLIER, po=PO, receipt=RECEIPT)[kind]
        ]
        * 2
    }
    result = run(make_request(**kwargs))
    ref = next(r for r in result.references if r.kind == kind)
    assert ref.usable and len(ref.source_record_ids) == 2
    assert len(result.receipts) == 1


@pytest.mark.parametrize("change", ["quantity", "target", "item", "unit", "malformed"])
def test_receipt_conflicts_and_relationships(change):
    other = {**RECEIPT}
    field, val = {
        "quantity": ("received_quantity", "20"),
        "target": ("po_line_number", "2"),
        "item": ("item_code", "OTHER"),
        "unit": ("unit", "BOX"),
        "malformed": ("po_line_number", ""),
    }[change]
    other[field] = val
    rows = [RECEIPT, other] if change in {"quantity", "target"} else [other]
    result = run(make_request(receipts=rows))
    assert not result.receipt_context_complete and not result.receipts[0].usable
    assert result.blockers
    if change in {"quantity", "target"}:
        assert "reference_key_conflict" in result.references[-1].issues or any(
            "reference_key_conflict" in r.issues for r in result.references
        )


def test_conflicting_supplier_and_po_headers():
    result = run(
        make_request(suppliers=[SUPPLIER, {**SUPPLIER, "supplier_name": "Other"}])
    )
    assert not result.links[0].confirmed
    result = run(
        make_request(pos=[PO, {**PO, "po_line_number": "2", "supplier_id": "MISSING"}])
    )
    assert not result.links[1].confirmed


def test_wrong_po_supplier():
    result = run(
        make_request(
            suppliers=[SUPPLIER, {**SUPPLIER, "supplier_id": "SUP-2"}],
            pos=[{**PO, "supplier_id": "SUP-2"}],
        )
    )
    assert result.links[0].confirmed and not result.links[1].confirmed
    assert "po_supplier_mismatch" in result.blockers


@pytest.mark.parametrize("where", ["result", "context", "confirmation"])
def test_scope_and_closed_input(where):
    req = make_request()
    raw = json.loads(req.model_dump_json())
    if where == "result":
        raw["extraction_result"]["identity"]["case_id"] = uid("foreign")
    elif where == "context":
        raw["context"]["identity"]["input_revision"] = "2"
    else:
        raw["expected_candidate_sets"] = []
    with pytest.raises(ValidationError):
        MatchingRequest.model_validate_json(json.dumps(raw))


@pytest.mark.parametrize("change", ["field", "citation", "hash", "support", "blocker"])
def test_replay_rejects_tampering(change):
    raw = json.loads(make_request().model_dump_json())
    if change == "field":
        raw["extraction_result"]["fields"][0]["value"] = "FAKE"
    elif change == "citation":
        raw["extraction_result"]["fields"][0]["original"]["references"][0][
            "text_raw"
        ] = "FAKE"
    elif change == "hash":
        raw["extraction_request"]["documents"][0]["content_hash"] = "0" * 64
    elif change == "support":
        raw["extraction_result"]["supporting_records"][0]["values"]["supplier_id"] = (
            "FAKE"
        )
    else:
        raw["extraction_result"]["blockers"] = ["FAKE"]
    with pytest.raises(ProcessingFailure):
        run(MatchingRequest.model_validate_json(json.dumps(raw)))


def confirmation(req, **changes):
    supplier = next(
        r for r in req.extraction_result.supporting_records if r.kind == "supplier"
    )
    binding = next(
        b for b in req.bindings if b.source_record_id == supplier.source_record_id
    )
    address = next(
        f
        for f in req.extraction_result.fields
        if f.field_path.endswith(".remit_to_address")
    )
    return Confirmation(
        confirmation_id=uid("confirmation"),
        identity=req.context.identity,
        relation="supplier",
        source="invoice",
        target_id=binding.record_id,
        actor_id=uid("reviewer"),
        authority_reference="local-review-1",
        recorded_at="2026-11-18T10:00:00Z",
        references=(*supplier.references, *address.original.references),
        **changes,
    )


def test_reviewer_confirmation_and_conflict():
    req = make_request(invoice=[{**HEADER, **LINE, "supplier_id": ""}])
    c = confirmation(req)
    result = run(req.model_copy(update={"confirmations": (c,)}))
    assert (
        result.links[0].method == "reviewer"
        and result.links[0].confirmation_id == c.confirmation_id
    )
    bad = c.model_copy(
        update={"identity": c.identity.model_copy(update={"input_revision": "2"})}
    )
    with pytest.raises(ProcessingFailure):
        run(req.model_copy(update={"confirmations": (bad,)}))
    with pytest.raises(ProcessingFailure):
        run(
            req.model_copy(
                update={
                    "confirmations": (
                        c,
                        c.model_copy(update={"confirmation_id": uid("other")}),
                    )
                }
            )
        )


def test_confirmation_cannot_target_unusable_record():
    req = make_request(
        invoice=[{**HEADER, **LINE, "supplier_id": ""}],
        suppliers=[SUPPLIER, {**SUPPLIER, "supplier_name": "Other"}],
    )
    with pytest.raises(ProcessingFailure):
        run(req.model_copy(update={"confirmations": (confirmation(req),)}))


class Scripted:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    async def suggest(self, data, timeout):
        self.calls += 1
        item = self.responses.pop(0)
        if isinstance(item, Exception):
            raise item
        return item(data) if callable(item) else item


def test_suggestion_cannot_narrow_or_confirm():
    req = make_request(invoice=[{**HEADER, **LINE, "supplier_id": ""}])
    baseline = run(req)
    adapter = Scripted([lambda data: Suggestions(links=(data.allowed[0],))])
    result = MatchingRunner(adapter)(req)
    assert result.links == baseline.links and result.candidates == baseline.candidates
    assert (
        result.suggestions.links
        and not result.links[0].confirmed
        and adapter.calls == 1
    )


@pytest.mark.parametrize("bad", ["target", "reference", "confirmation"])
def test_invalid_suggestion_no_repair(bad):
    def response(data):
        raw = json.loads(Suggestions(links=(data.allowed[0],)).model_dump_json())
        if bad == "target":
            raw["links"][0]["target_id"] = uid("invented")
        elif bad == "reference":
            raw["links"][0]["references"][0]["text_raw"] = "FAKE"
        else:
            raw["links"][0]["confirmed"] = True
        return raw

    adapter = Scripted([response])
    req = make_request(invoice=[{**HEADER, **LINE, "supplier_id": ""}])
    result = MatchingRunner(adapter)(req)
    assert result.warnings and not result.suggestions.links and adapter.calls == 1


def fast_budget():
    async def sleep(delay):
        pass

    return Budget(sleep=sleep, jitter=lambda: 0)


def test_transient_retry_and_failure():
    req = make_request(invoice=[{**HEADER, **LINE, "supplier_id": ""}])
    adapter = Scripted([TransientError("timeout"), TransientError("server")])
    result = MatchingRunner(adapter, budget_factory=fast_budget)(req)
    assert (
        len(result.attempts) == 2 and result.warnings and not result.links[0].confirmed
    )


def test_deadline_and_retry_after():
    req = make_request(invoice=[{**HEADER, **LINE, "supplier_id": ""}])
    adapter = Scripted([TransientError("rate_limit", 999)])
    result = MatchingRunner(adapter, budget_factory=fast_budget)(req)
    assert len(result.attempts) == 1 and result.warnings
    budget = Budget()
    budget.deadline = budget.clock() - 1
    with pytest.raises(ProcessingFailure, match="deadline_exhausted"):
        asyncio.run(MatchingRunner().run(req, budget=budget))


def test_final_validation_detects_mutation():
    req = make_request()
    result = run(req)
    allowed = suggestion_input(result.links, result.candidates, result.references)
    for update in (
        {"identity": result.identity.model_copy(update={"input_revision": "2"})},
        {"links": result.links[:-1]},
        {"candidates": (result.candidates[0].model_copy(update={"complete": False}),)},
    ):
        with pytest.raises(ValueError):
            validate_result(result.model_copy(update=update), result, allowed)


def test_bounds_and_cli():
    req = make_request()
    with pytest.raises(ValueError):
        read_request(io.BytesIO(b"{}"))
    proc = subprocess.run(
        [sys.executable, "-m", "src.matching_worker"],
        input=req.model_dump_json(),
        text=True,
        cwd=ROOT,
        capture_output=True,
    )
    assert (
        proc.returncode == 0 and json.loads(proc.stdout)["production_eligible"] is False
    )
    for data, code in [
        ("{}", 2),
        (req.model_dump_json().replace('"value":"SIR-1"', '"value":"FAKE"'), 1),
    ]:
        proc = subprocess.run(
            [sys.executable, "-m", "src.matching_worker"],
            input=data,
            text=True,
            cwd=ROOT,
            capture_output=True,
        )
        assert (
            proc.returncode == code
            and not proc.stdout
            and "Traceback" not in proc.stderr
        )
