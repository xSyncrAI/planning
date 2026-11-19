"""Bounded standalone reconciliation with evidence replay and final fact validation."""

import asyncio
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from src.contracts.matching import SuggestionInput
from src.contracts.reconciliation import (
    MAX_BYTES,
    ReconciliationRequest,
    ReconciliationResult,
)
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.extraction_parser import parse
from src.workflows.matching import computed_result
from src.workflows.matching import validate_result as validate_matching
from src.workflows.matching_evidence import verify
from src.workflows.matching_links import suggestion_input
from src.workflows.packs.procure_to_pay.rules import Engine


class State(TypedDict):
    request: ReconciliationRequest
    budget: Budget
    result: ReconciliationResult


def validate_result(result, expected):
    result = ReconciliationResult.model_validate_json(result.model_dump_json())
    if result != expected:
        raise ValueError("reconciliation_result_mismatch")
    nodes = {n.id: n for n in result.provenance}
    if len(nodes) != len(result.provenance) or len(
        {c.id for c in result.checks}
    ) != len(result.checks):
        raise ValueError("duplicate_observation")
    visited, active = set(), set()

    def visit(key):
        if key not in nodes or key in active:
            raise ValueError("invalid_lineage")
        if key in visited:
            return
        active.add(key)
        for parent in nodes[key].parents:
            visit(parent)
        active.remove(key)
        visited.add(key)

    for check in result.checks:
        for key in check.references:
            visit(key)
    return result


class ReconciliationRunner:
    def __init__(self, parser=parse, budget_factory=Budget):
        self.parser, self.budget_factory = parser, budget_factory
        g = StateGraph(State)
        steps = ("verify_evidence", "run_checks", "validate_result")
        for step in steps:
            g.add_node(step, getattr(self, step))
        g.add_edge(START, steps[0])
        for a, b in zip(steps, steps[1:], strict=False):
            g.add_edge(a, b)
        g.add_edge(steps[-1], END)
        self.graph = g.compile()

    async def verify_evidence(self, state):
        edges = 0
        for entry in state["request"].entries:
            req = entry.matching_request
            fields, records = await verify(req, state["budget"], self.parser)
            doc = next(
                d
                for d in req.extraction_request.documents
                if d.document_id == req.extraction_request.invoice_document_id
            )
            if doc.profile == "csv" and not any(
                r.kind == "invoice" and r.group == req.extraction_request.invoice_group
                for r in doc.records
            ):
                raise ValueError("invoice_membership")
            expected = computed_result(req, fields, records)
            edges += sum(len(c.candidate_ids) for c in expected.candidates)
            if edges > 5000:
                raise ValueError("aggregate_candidate_limit")
            allowed = (
                suggestion_input(
                    expected.links, expected.candidates, expected.references, fields
                )
                if entry.matching_result.suggestions.links
                else SuggestionInput(allowed=())
            )
            validate_matching(entry.matching_result, expected, allowed)
        return {}

    async def run_checks(self, state):
        return dict(result=Engine(state["request"], state["budget"]).run())

    async def validate_result(self, state):
        return dict(
            result=validate_result(
                state["result"], Engine(state["request"], state["budget"]).run()
            )
        )

    async def run(self, request, *, budget=None):
        budget = budget or self.budget_factory()
        try:
            raw = request.model_dump_json()
            if len(raw.encode()) > MAX_BYTES:
                raise ValueError("input_too_large")
            req = ReconciliationRequest.model_validate_json(raw)

            async def execute():
                state = await self.graph.ainvoke(dict(request=req, budget=budget))
                raw = state["result"].model_dump_json()
                if len(raw.encode()) > MAX_BYTES:
                    raise ValueError("output_too_large")
                budget.remaining("serialization")
                return ReconciliationResult.model_validate_json(raw)

            return await budget.local("reconciliation", execute)
        except ProcessingFailure:
            raise
        except Exception as exc:
            raise ProcessingFailure(
                "invalid_reconciliation_input_or_result", "reconciliation"
            ) from exc

    def __call__(self, request):
        return asyncio.run(self.run(request))
