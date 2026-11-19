"""Finite explanation graph over replay-verified reconciliation, with optional AI."""

import asyncio
import json
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from src.contracts.explanation import (
    MAX_BYTES,
    MAX_PROVIDER_BYTES,
    MAX_RESPONSE_BYTES,
    ExplanationAttempt,
    ExplanationRequest,
    ExplanationResult,
    Selection,
)
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.explanation_facts import (
    case_index,
    catalogue,
    defaults,
    mandatory,
    render,
    validate_selection,
)
from src.workflows.reconciliation import ReconciliationRunner

STEPS = (
    "verify_context",
    "build_claims",
    "build_deterministic_draft",
    "present_or_fallback",
    "validate_result",
)


class State(TypedDict):
    request: ExplanationRequest
    verified: object
    budget: Budget
    findings: tuple
    notices: tuple
    ids: tuple
    method: str
    warnings: tuple
    result: ExplanationResult
    record_start: int


def projection(findings, provenance):
    # Ordering needs computed facts, not raw source text or the full provenance DAG.
    # Canonical output retains the citations; none need be exposed for ID selection.
    return {
        "required_ids": sorted(mandatory(findings)),
        "findings": [
            {
                "check": {
                    "id": f.check.id,
                    "check_type": f.check.check_type,
                    "result": f.check.result,
                    "scope": f.check.scope,
                    "participants": [
                        p.model_dump(mode="json") for p in f.check.participants
                    ],
                    "compared": f.check.compared,
                    "codes": f.check.codes,
                    "issue_category": f.check.issue_category,
                    "applicability": f.check.applicability,
                }
            }
            for f in findings
        ],
    }


def validate_result(result, verified, budget):
    result = ExplanationResult.model_validate_json(result.model_dump_json())
    findings, notices = catalogue(verified, budget)
    ids = validate_selection(Selection(finding_ids=result.selected_ids), findings)
    if (
        result.reconciliation != verified
        or result.findings != findings
        or result.notices != notices
        or result.citation_index != verified.provenance
        or result.case_findings != case_index(verified)
        or result.selected_ids != ids
        or result.sentences != render(ids, findings, notices)
        or result.steps != STEPS
    ):
        raise ValueError("explanation_result_mismatch")
    if result.method != "model_selected" and ids != defaults(findings):
        raise ValueError("incomplete_deterministic_summary")
    if result.method == "deterministic" and (
        result.attempts
        or result.provider_records
        or result.warnings
        or result.model_version is not None
        or result.prompt_version is not None
    ):
        raise ValueError("invalid_deterministic_metadata")
    if result.method == "deterministic_fallback" and not result.warnings:
        raise ValueError("missing_fallback_warning")
    budget.remaining("validate_result")
    return result


class ExplanationRunner:
    def __init__(self, provider=None, *, reconciliation=None, budget_factory=None):
        self.provider = provider
        self.reconciliation = reconciliation or ReconciliationRunner()
        self.budget_factory = budget_factory or (
            lambda: Budget(attempt_factory=ExplanationAttempt)
        )
        g = StateGraph(State)
        for step in STEPS:
            g.add_node(step, getattr(self, step))
        g.add_edge(START, STEPS[0])
        for a, b in zip(STEPS, STEPS[1:], strict=False):
            g.add_edge(a, b)
        g.add_edge(STEPS[-1], END)
        self.graph = g.compile()

    async def verify_context(self, state):
        req = state["request"]
        verified = await self.reconciliation.run(
            req.reconciliation_request, budget=state["budget"]
        )
        if verified != req.reconciliation_result:
            raise ValueError("recorded_reconciliation_mismatch")
        return {"verified": verified}

    async def build_claims(self, state):
        findings, notices = catalogue(state["verified"], state["budget"])
        return {"findings": findings, "notices": notices}

    async def build_deterministic_draft(self, state):
        state["budget"].remaining("build_deterministic_draft")
        return {
            "ids": defaults(state["findings"]),
            "method": "deterministic",
            "warnings": (),
        }

    async def present_or_fallback(self, state):
        if self.provider is None:
            return {}
        budget = state["budget"]
        data = projection(state["findings"], state["verified"].provenance)
        raw = json.dumps(data, ensure_ascii=False, separators=(",", ":")).encode()
        try:
            if len(raw) > MAX_PROVIDER_BYTES:
                raise ValueError("presentation_limit")
            if hasattr(self.provider, "preflight"):
                self.provider.preflight(data)
        except ValueError:
            budget.remaining("present_or_fallback")
            return {
                "method": "deterministic_fallback",
                "warnings": ("explanation_fallback:presentation_limit",),
            }

        def validate(response):
            if isinstance(response, Selection):
                size = len(response.model_dump_json().encode())
            else:
                size = len(json.dumps(response).encode())
            if size > MAX_RESPONSE_BYTES:
                raise ValueError("presentation_response_limit")
            return validate_selection(response, state["findings"])

        try:
            ids = await budget.call(
                "explain",
                lambda timeout: self.provider.present(data, timeout),
                validate,
            )
            return {"ids": ids, "method": "model_selected"}
        except ProcessingFailure as exc:
            budget.remaining("present_or_fallback")
            return {
                "method": "deterministic_fallback",
                "warnings": ("explanation_fallback:" + exc.code,),
            }

    async def validate_result(self, state):
        records = tuple(getattr(self.provider, "records", ()))[state["record_start"] :]
        result = ExplanationResult(
            reconciliation=state["verified"],
            findings=state["findings"],
            notices=state["notices"],
            citation_index=state["verified"].provenance,
            case_findings=case_index(state["verified"]),
            selected_ids=state["ids"],
            sentences=render(state["ids"], state["findings"], state["notices"]),
            method=state["method"],
            warnings=state["warnings"],
            attempts=tuple(
                ExplanationAttempt.model_validate(
                    {
                        k: v
                        for k, v in a.model_dump().items()
                        if k in ExplanationAttempt.model_fields
                    }
                )
                for a in state["budget"].attempts
                if a.stage == "explain"
            ),
            provider_records=records,
            model_version=next(
                (r.returned_model for r in reversed(records) if r.returned_model), None
            ),
            prompt_version=getattr(self.provider, "prompt_version", None)
            if records
            else None,
            steps=STEPS,
        )
        return {"result": validate_result(result, state["verified"], state["budget"])}

    async def run(self, request, *, budget=None):
        budget = budget or self.budget_factory()
        try:
            raw = request.model_dump_json()
            if len(raw.encode()) > MAX_BYTES:
                raise ValueError("explanation_input_limit")
            req = ExplanationRequest.model_validate_json(raw)

            async def execute():
                state = await self.graph.ainvoke(
                    {
                        "request": req,
                        "budget": budget,
                        "record_start": len(getattr(self.provider, "records", ())),
                    }
                )
                raw = state["result"].model_dump_json()
                if len(raw.encode()) > MAX_BYTES:
                    raise ValueError("explanation_output_limit")
                budget.remaining("serialization")
                return ExplanationResult.model_validate_json(raw)

            return await budget.local("explanation", execute)
        except ProcessingFailure:
            raise
        except Exception as exc:
            raise ProcessingFailure(
                "invalid_explanation_input_or_result", "explanation"
            ) from exc

    def __call__(self, request):
        return asyncio.run(self.run(request))
