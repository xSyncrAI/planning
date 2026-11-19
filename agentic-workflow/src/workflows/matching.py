"""Sequential, bounded local matching graph with independently checked output."""

import asyncio
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from src.contracts.matching import (
    MatchingRequest,
    MatchingResult,
    SuggestionInput,
    Suggestions,
)
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.extraction_parser import parse
from src.workflows.matching_evidence import verify
from src.workflows.matching_links import deterministic, suggestion_input
from src.workflows.matching_references import build_references

STEPS = (
    "verify_evidence",
    "resolve_references",
    "match_records",
    "suggest_matches",
    "validate_result",
)


class State(TypedDict):
    request: MatchingRequest
    budget: Budget
    fields: tuple
    records: tuple
    references: tuple
    receipts: tuple
    links: tuple
    candidates: tuple
    suggestions: Suggestions
    warnings: tuple
    result: MatchingResult


def validate_suggestions(response, allowed):
    response = Suggestions.model_validate(response)
    choices = {(a.relation, a.source, a.target_id): a for a in allowed.allowed}
    seen = set()
    for link in response.links:
        key = (link.relation, link.source, link.target_id)
        if (
            key in seen
            or key not in choices
            or not set(link.references)
            <= (set(choices[key].references) | set(allowed.source_references))
        ):
            raise ValueError("invalid_suggestion")
        seen.add(key)
    return response


def computed_result(request, fields, records):
    refs, receipts = build_references(records, request.bindings)
    links, candidates = deterministic(request, fields, refs)
    blockers = set(request.extraction_result.blockers)
    blockers.update(i for link in links for i in link.issues)
    blockers.update(i for ref in refs for i in ref.issues)
    if not request.context.receipts:
        blockers.add("receipt_context_incomplete")
    if not all(c.complete for c in candidates):
        blockers.add("candidate_context_incomplete")
    if not fields:
        blockers.add("invoice_identity_unavailable")
    return MatchingResult(
        identity=request.context.identity,
        batch_id=request.context.batch_id,
        links=links,
        confirmations=tuple(
            sorted(request.confirmations, key=lambda c: c.confirmation_id)
        ),
        candidates=candidates,
        references=refs,
        receipts=receipts,
        receipt_context_complete=request.context.receipts
        and all(r.usable for r in receipts),
        blockers=tuple(sorted(blockers)),
        steps=STEPS,
    )


def validate_result(result, expected, allowed):
    result = MatchingResult.model_validate_json(result.model_dump_json())
    fixed = {"suggestions", "warnings", "attempts"}
    if result.model_dump(exclude=fixed) != expected.model_dump(exclude=fixed):
        raise ValueError("matching_result_mismatch")
    validate_suggestions(result.suggestions, allowed)
    return result


class MatchingRunner:
    def __init__(self, provider=None, parser=parse, budget_factory=Budget):
        self.provider, self.parser, self.budget_factory = (
            provider,
            parser,
            budget_factory,
        )
        g = StateGraph(State)
        for step in STEPS:
            g.add_node(step, getattr(self, step))
        g.add_edge(START, STEPS[0])
        for a, b in zip(STEPS, STEPS[1:], strict=False):
            g.add_edge(a, b)
        g.add_edge(STEPS[-1], END)
        self.graph = g.compile()

    async def verify_evidence(self, state):
        fields, records = await verify(state["request"], state["budget"], self.parser)
        return dict(fields=fields, records=records)

    async def resolve_references(self, state):
        refs, receipts = build_references(state["records"], state["request"].bindings)
        return dict(references=refs, receipts=receipts)

    async def match_records(self, state):
        links, candidates = deterministic(
            state["request"], state["fields"], state["references"]
        )
        return dict(links=links, candidates=candidates)

    async def suggest_matches(self, state):
        if not self.provider:
            return dict(suggestions=Suggestions(), warnings=())
        allowed = suggestion_input(
            state["links"], state["candidates"], state["references"], state["fields"]
        )
        if not allowed.allowed:
            return dict(suggestions=Suggestions(), warnings=())
        try:
            response = await state["budget"].call(
                "match",
                lambda timeout: self.provider.suggest(allowed, timeout),
                lambda r: validate_suggestions(r, allowed),
            )
            return dict(suggestions=response, warnings=())
        except ProcessingFailure as exc:
            state["budget"].remaining("match")
            return dict(
                suggestions=Suggestions(),
                warnings=("matching_unavailable:" + exc.code,),
            )

    async def validate_result(self, state):
        expected = computed_result(state["request"], state["fields"], state["records"])
        # Verify stage output independently; no node can assert an extra confirmed link.
        if (
            state["links"],
            state["candidates"],
            state["references"],
            state["receipts"],
        ) != (
            expected.links,
            expected.candidates,
            expected.references,
            expected.receipts,
        ):
            raise ValueError("stage_result_mismatch")
        result = expected.model_copy(
            update=dict(
                suggestions=state["suggestions"],
                warnings=state["warnings"],
                attempts=tuple(state["budget"].attempts),
            )
        )
        allowed = (
            suggestion_input(
                expected.links,
                expected.candidates,
                expected.references,
                state["fields"],
            )
            if result.suggestions.links
            else SuggestionInput(allowed=())
        )
        return dict(result=validate_result(result, expected, allowed))

    async def run(self, request, *, budget=None):
        budget = budget or self.budget_factory()
        try:
            req = MatchingRequest.model_validate_json(request.model_dump_json())

            async def execute():
                state = await self.graph.ainvoke(dict(request=req, budget=budget))
                budget.remaining("validate_result")
                return MatchingResult.model_validate_json(
                    state["result"].model_dump_json()
                )

            return await budget.local("matching", execute)
        except ProcessingFailure as exc:
            exc.attempts = tuple(budget.attempts)
            raise
        except Exception as exc:
            failure = ProcessingFailure("invalid_matching_input_or_result", "matching")
            failure.attempts = tuple(budget.attempts)
            raise failure from exc

    def __call__(self, request):
        return asyncio.run(self.run(request))
