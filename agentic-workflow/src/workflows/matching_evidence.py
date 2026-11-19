"""Replay evidence validation without replaying historical provider calls."""

from src.contracts.extraction import Proposal
from src.workflows.extraction import (
    ExtractionRunner,
    checked_fields,
    normalized_proposal,
    verify_proposal,
)
from src.workflows.extraction_parser import parse

REAL_PROVIDERS = {"openai", "anthropic"}
TRANSIENT_OUTCOMES = {"connection", "timeout", "rate_limit", "server"}
# Explicit attempt outcome -> provider record status mapping per real provider.
# A budget-deadline timeout interrupts the adapter before it can classify the
# attempt: Anthropic then records "cancelled", the unchanged OpenAI adapter
# keeps its default "failed". Every other outcome must match exactly.
RECORD_STATUS_FOR_OUTCOME = {
    provider: {
        "completed": {"completed"},
        "connection": {"connection"},
        "rate_limit": {"rate_limit"},
        "server": {"server"},
        "timeout": {"timeout", interrupted},
    }
    for provider, interrupted in (("anthropic", "cancelled"), ("openai", "failed"))
}


def attributed_provider(supplied):
    """The single provider a dispatched PDF result is attributed to, after checking
    that field methods, attempts and provider records agree (xSyncrAI-070).

    Corrected fields keep method "correction". Supported histories are one
    completed attempt, or one transient failure then a completed retry. Each
    real-provider attempt's outcome must agree with its record's status.
    """
    attempts, records = supplied.attempts, supplied.provider_records
    providers = {a.provider for a in attempts}
    methods = {f.method for f in supplied.fields if f.method != "correction"}
    outcomes = [a.outcome for a in attempts]
    if (
        len(providers) != 1
        or not methods <= providers
        or [a.number for a in attempts] != list(range(1, len(attempts) + 1))
        or outcomes[-1] != "completed"
        or not set(outcomes[:-1]) <= TRANSIENT_OUTCOMES
    ):
        raise ValueError("invalid_extraction_attribution")
    provider = next(iter(providers))
    if provider not in REAL_PROVIDERS:
        if records or any(
            (a.requested_model, a.model_version, a.prompt_version) != (None,) * 3
            for a in attempts
        ):
            raise ValueError("invalid_extraction_attribution")
        return provider
    requested = {a.requested_model for a in attempts}
    if (
        len(records) != len(attempts)
        or len(requested) != 1
        or None in requested
        or any(
            (a.requested_model, a.model_version, a.prompt_version)
            != (r.requested_model, r.returned_model, r.prompt_version)
            or r.status not in RECORD_STATUS_FOR_OUTCOME[provider][a.outcome]
            for a, r in zip(attempts, records, strict=True)
        )
        # Anthropic requests no fallbacks: the completion must be the requested model.
        or (provider == "anthropic" and attempts[-1].model_version not in requested)
    ):
        raise ValueError("invalid_extraction_attribution")
    return provider


async def verify(request, budget, parser=parse):
    req = request.extraction_request
    supplied = request.extraction_result
    state = await ExtractionRunner(parser=parser).resolve_snapshot(
        {"request": req, "budget": budget}
    )
    doc = state["documents"][req.invoice_document_id][0]
    limitations = state["limitations"]
    if limitations or doc.profile == "csv":
        # Nothing is dispatched on these paths, so no attempt or record may exist.
        if supplied.attempts or supplied.provider_records:
            raise ValueError("invalid_extraction_attribution")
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
        method = attributed_provider(supplied)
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
