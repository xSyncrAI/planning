import asyncio
import io
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.contracts.extraction import Correction, ExtractionRequest
from src.contracts.matching import MatchingRequest
from src.matching_worker import MAX_INPUT, read_request
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_pdf import parse_pdf
from src.workflows.extraction_scripted import ScriptedExtractor
from src.workflows.matching import MatchingRunner
from src.workflows.matching_references import build_references
from tests.extraction.helpers import HEADER, LINE, uid
from tests.matching.helpers import make_request, wrap

EXAMPLES = Path(__file__).resolve().parents[2] / "examples/extraction"


async def local_parser(data, timeout):
    return parse_pdf(data)


def pdf_request():
    req = ExtractionRequest.model_validate_json(
        (EXAMPLES / "classic-request.json").read_bytes()
    )
    return wrap(req, ExtractionRunner(ScriptedExtractor(), parser=local_parser)(req))


def test_pdf_replay_without_model_and_tampering():
    req = pdf_request()
    result = MatchingRunner(parser=local_parser)(req)
    assert not result.attempts and result.blockers
    assert result.candidates[0].uncertainty_scope == "batch"
    raw = json.loads(req.model_dump_json())
    raw["extraction_result"]["fields"][0]["original"]["references"][0]["text_raw"] = (
        "FAKE"
    )
    with pytest.raises(ProcessingFailure):
        MatchingRunner(parser=local_parser)(
            MatchingRequest.model_validate_json(json.dumps(raw))
        )


def test_pdf_item_is_not_canonical():
    req = pdf_request()
    # Exercise the actual PDF evidence bridge with matching synthetic references.
    from tests.matching.helpers import PO, SUPPLIER, reference_document

    supplier = next(
        f.value
        for f in req.extraction_result.fields
        if f.field_path == "header.supplier_id"
    )
    po = next(
        f.value
        for f in req.extraction_result.fields
        if f.field_path == "header.po_number"
    )
    item = next(
        f.value
        for f in req.extraction_result.fields
        if f.field_path == "lines.1.item_code"
    )
    docs = (
        reference_document("supplier", [{**SUPPLIER, "supplier_id": supplier}]),
        reference_document(
            "po", [{**PO, "supplier_id": supplier, "po_number": po, "item_code": item}]
        ),
    )
    # Rebind documents to this request's original scope and normalize their citations.
    from src.workflows.extraction_evidence import normalized

    scoped = []
    for doc in docs:
        doc = doc.model_copy(
            update={
                "organization_id": req.context.identity.organization_id,
                "snapshot_id": req.context.identity.snapshot_id,
            }
        )
        doc = doc.model_copy(
            update={
                "records": normalized(
                    doc, doc.content.encode(), [r.source_record_id for r in doc.records]
                )
            }
        )
        scoped.append(doc)
    er = req.extraction_request.model_copy(
        update={"documents": (*req.extraction_request.documents, *scoped)}
    )
    result = ExtractionRunner(ScriptedExtractor(), parser=local_parser)(er)
    request = wrap(er, result)
    matched = MatchingRunner(parser=local_parser)(request)
    assert matched.links[0].confirmed
    # Explicit line reference and agreeing item can confirm PDF identity.
    assert matched.links[-1].confirmed
    # Without the line reference, the PDF item alone cannot resolve or narrow.
    parsed = asyncio.run(
        local_parser(__import__("base64").b64decode(er.documents[0].content), 10)
    )

    class MissingLine(ScriptedExtractor):
        async def extract(self, doc, data, timeout):
            proposal = await super().extract(doc, data, timeout)
            return proposal.model_copy(
                update={
                    "fields": tuple(
                        f.model_copy(update={"raw": None, "references": ()})
                        if f.field_path == "lines.1.po_line_number"
                        else f
                        for f in proposal.fields
                    )
                }
            )

    missing = ExtractionRunner(MissingLine(), parser=local_parser)(er)
    unmatched = MatchingRunner(parser=local_parser)(wrap(er, missing))
    assert not unmatched.links[-1].confirmed
    assert unmatched.candidates[0].basis == "confirmed_supplier"
    assert parsed["line_count"] == 1


def test_correction_lineage_and_replay():
    req = make_request(invoice=[{**HEADER, **LINE, "supplier_id": "BAD"}])
    field = next(
        f for f in req.extraction_result.fields if f.field_path.endswith(".supplier_id")
    )
    correction = Correction(
        correction_id=uid("correction"),
        organization_id=req.context.identity.organization_id,
        case_id=req.context.identity.case_id,
        input_revision="1",
        field_path=field.field_path,
        replacement_raw="SUP-1",
        actor_id=uid("actor"),
        authority_reference="local-correction",
        recorded_at="2026-11-18T10:00:00Z",
    )
    er = req.extraction_request.model_copy(update={"corrections": (correction,)})
    result = MatchingRunner()(wrap(er, ExtractionRunner()(er)))
    assert result.links[0].confirmed and result.links[0].correction_ids == (
        correction.correction_id,
    )
    assert "BAD" in [r.text_raw for r in result.links[0].references]


@pytest.mark.parametrize(
    "bad",
    [
        "duplicate_binding",
        "duplicate_target",
        "duplicate_confirmation",
        "too_many",
        "label",
    ],
)
def test_contract_rejections(bad):
    raw = json.loads(make_request().model_dump_json())
    if bad == "duplicate_binding":
        raw["bindings"].append(raw["bindings"][0])
    elif bad == "duplicate_target":
        raw["bindings"][1]["record_id"] = raw["bindings"][0]["record_id"]
    elif bad == "too_many":
        raw["bindings"] *= 400
    elif bad == "label":
        raw["extraction_result"]["expected_outcome"] = "auto_cleared"
    else:
        raw["context"]["identity"]["batch_context_version"] = "2"
    with pytest.raises(ValidationError):
        MatchingRequest.model_validate_json(json.dumps(raw))


def test_input_bound():
    with pytest.raises(ValueError, match="input_too_large"):
        read_request(io.BytesIO(b" " * (MAX_INPUT + 1)))


def test_reference_order_invariance():
    req = make_request()
    records = req.extraction_result.supporting_records
    assert build_references(records, req.bindings) == build_references(
        tuple(reversed(records)), tuple(reversed(req.bindings))
    )


def test_optional_cancellation_stops_work():
    stopped = []

    class Hanging:
        async def suggest(self, data, timeout):
            try:
                await asyncio.sleep(60)
            finally:
                stopped.append(True)

    req = make_request(invoice=[{**HEADER, **LINE, "supplier_id": ""}])

    async def probe():
        budget = Budget()
        budget.deadline = budget.clock() + 0.15
        with pytest.raises(ProcessingFailure, match="deadline_exhausted"):
            await MatchingRunner(Hanging()).run(req, budget=budget)

    asyncio.run(probe())
    assert stopped == [True]


def test_shared_budget_does_not_reset_operation():
    req = make_request(invoice=[{**HEADER, **LINE, "supplier_id": ""}])

    class Provider:
        async def suggest(self, data, timeout):
            raise AssertionError("must not dispatch")

    budget = Budget()
    budget.operations.add("match")
    result = asyncio.run(MatchingRunner(Provider()).run(req, budget=budget))
    assert (
        result.warnings == ("matching_unavailable:operation_already_used",)
        and not result.attempts
    )


def test_unsupported_invoice_retains_limitation():
    from tests.extraction.helpers import request

    er = request(b"synthetic unsupported text", profile="txt")
    result = MatchingRunner()(wrap(er, ExtractionRunner()(er)))
    assert "unsupported_layout" in result.blockers
    assert "invoice_identity_unavailable" in result.blockers


def test_corrected_item_alone_is_not_fixture_canonical():
    req = make_request(
        invoice=[
            {
                **HEADER,
                **LINE,
                "po_number": "",
                "po_line_number": "",
                "item_code": "BAD",
            }
        ]
    )
    f = next(
        f for f in req.extraction_result.fields if f.field_path.endswith(".item_code")
    )
    correction = Correction(
        correction_id=uid("item-correction"),
        organization_id=req.context.identity.organization_id,
        case_id=req.context.identity.case_id,
        input_revision="1",
        field_path=f.field_path,
        replacement_raw="OTHER",
        actor_id=uid("actor"),
        authority_reference="local-correction",
        recorded_at="2026-11-18T10:00:00Z",
    )
    er = req.extraction_request.model_copy(update={"corrections": (correction,)})
    result = MatchingRunner()(wrap(er, ExtractionRunner()(er)))
    assert (
        result.candidates[0].basis == "confirmed_supplier"
        and result.candidates[0].candidate_ids
    )


def test_cross_document_key_and_header_conflicts():
    from tests.matching.helpers import PO, reference_document

    req = make_request()
    doc = reference_document("po", [{**PO, "ordered_quantity": "999"}])
    # New technical identities for an independent ingestion, even with the same key.
    from tests.extraction.helpers import document

    doc = document(doc.content.encode(), name="second-po")
    er = req.extraction_request.model_copy(
        update={"documents": (*req.extraction_request.documents, doc)}
    )
    result = MatchingRunner()(wrap(er, ExtractionRunner()(er)))
    assert not result.links[1].confirmed and not result.candidates[0].complete
    assert any("reference_key_conflict" in r.issues for r in result.references)


def test_repeated_printed_lines_preserve_technical_sources():
    req = make_request(invoice=[{**HEADER, **LINE}, {**HEADER, **LINE}])
    result = MatchingRunner()(req)
    assert len(result.candidates) == 2
    assert len({c.source for c in result.candidates}) == 2
    assert any("repeated_line_number" in b for b in result.blockers)


def test_candidate_edge_limit_rejects_instead_of_truncating():
    from tests.matching.helpers import PO

    invoices = [
        {
            **HEADER,
            **LINE,
            "line_number": str(i + 1),
            "po_line_number": "",
            "item_code": "",
        }
        for i in range(6)
    ]
    pos = [{**PO, "po_line_number": str(i + 1)} for i in range(835)]
    req = make_request(invoice=invoices, pos=pos, receipts=[])
    with pytest.raises(ProcessingFailure):
        MatchingRunner()(req)
