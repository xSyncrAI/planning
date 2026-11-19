"""Replay evidence validation without replaying historical provider calls."""

from src.contracts.extraction import Proposal
from src.workflows.extraction import (
    ExtractionRunner,
    checked_fields,
    normalized_proposal,
    verify_proposal,
)
from src.workflows.extraction_parser import parse


async def verify(request, budget, parser=parse):
    req = request.extraction_request
    supplied = request.extraction_result
    state = await ExtractionRunner(parser=parser).resolve_snapshot(
        {"request": req, "budget": budget}
    )
    doc = state["documents"][req.invoice_document_id][0]
    limitations = state["limitations"]
    if limitations:
        proposal = Proposal(fields=())
        method = "scripted"
    elif doc.profile == "csv":
        proposal = normalized_proposal(doc, req.invoice_group)
        method = "normalized"
    else:
        proposal = verify_proposal(
            Proposal(fields=tuple(f.original for f in supplied.fields)),
            doc,
            state["parsed"],
        )
        methods = {f.method for f in supplied.fields if f.method != "correction"}
        if not methods <= {"openai", "anthropic", "scripted"} or len(methods) > 1:
            raise ValueError("invalid_extraction_method")
        method = next(iter(methods), "scripted")
    fields = checked_fields(req, proposal, doc, method)
    blockers = tuple(
        sorted({f.field_path + ":" + i.code for f in fields for i in f.findings})
    )
    supporting = tuple(
        r
        for d, _ in state["documents"].values()
        for r in d.records
        if d.document_id != req.invoice_document_id
    )
    if (
        fields != supplied.fields
        or supporting != supplied.supporting_records
        or (blockers or limitations) != supplied.blockers
        or limitations != supplied.limitations
    ):
        raise ValueError("extraction_replay_mismatch")
    budget.remaining("verify_evidence")
    return fields, supporting
