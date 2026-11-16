"""Credential-free business graph with real arithmetic and explicit rule stubs."""

import asyncio
from decimal import ROUND_HALF_UP, Decimal, localcontext
from typing import TypedDict
from uuid import NAMESPACE_URL, uuid4, uuid5

from langgraph.graph import END, START, StateGraph

from src.contracts.business import (
    Analysis,
    BusinessRequest,
    BusinessResult,
    Claim,
    Derived,
    Execution,
    ExplainInput,
    Explanation,
    Extraction,
    FieldName,
    Link,
    MatchInput,
    Observation,
    Suggestion,
    ValidatedField,
    field_finding,
    typed_value,
)
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.business_evidence import resolve
from src.workflows.business_providers import StubProvider

STEPS = (
    "resolve_evidence",
    "extract_fields",
    "validate_and_correct",
    "match_records",
    "run_checks",
    "build_analysis",
    "explain_or_fallback",
    "validate_result",
)


class State(TypedDict, total=False):
    request: BusinessRequest
    budget: Budget
    attempt_id: str
    steps: tuple[str, ...]
    extraction: Extraction
    fields: tuple[ValidatedField, ...]
    links: Link
    checks: tuple[Observation, ...]
    lineage: tuple[Derived, ...]
    analysis: Analysis
    explanation: Explanation
    warnings: tuple[str, ...]
    result: BusinessResult


def identity(request, name):
    return str(uuid5(NAMESPACE_URL, request.metadata.request_id + "/" + name))


def validate_extraction(response, request):
    extracted = Extraction.model_validate(response)
    sources = {s.reference_id: s for s in request.sources}
    for field in extracted.fields:
        source = sources.get(field.reference_id)
        if source is None or (field.name, field.raw) != (
            source.location.column,
            source.text_raw,
        ):
            raise ValueError("Extraction source mismatch")
    return extracted


def validate_explanation(response, checks):
    explanation = Explanation.model_validate(response)
    expected = tuple(Claim(check_id=c.check_id, result=c.result) for c in checks)
    if explanation.claims != expected:
        raise ValueError("Explanation is not supported by checks")
    return explanation


def validate_result(result, request):
    """Semantic checks supplement schema validation at the final boundary."""
    result = BusinessResult.model_validate(result)
    if result.metadata != request.metadata or result.sources != request.sources:
        raise ValueError("Result correlation or source membership mismatch")
    validate_extraction(
        Extraction(
            fields=tuple(
                {"name": f.name, "raw": f.raw, "reference_id": f.reference_id}
                for f in result.fields
            )
        ),
        request,
    )
    for field in result.fields:
        value = typed_value(field.name, field.raw)
        finding = field_finding(field.name, field.raw)
        if field.value != value or field.finding != finding:
            raise ValueError("Invalid typed field")
    sources = {s.reference_id for s in request.sources}
    derived = {d.reference_id: d for d in result.lineage}
    if len(derived) != len(result.lineage) or sources & derived.keys():
        raise ValueError("Duplicate lineage identity")
    visited, visiting = set(), set()

    def visit(key):
        if key in sources or key in visited:
            return
        if key in visiting or key not in derived:
            raise ValueError("Invalid derived lineage")
        visiting.add(key)
        d = derived[key]
        if (d.snapshot_id, d.batch_context_version, d.rule_version) != (
            request.context.snapshot_id,
            request.metadata.batch_context_version,
            request.metadata.rule_version,
        ) or not d.inputs:
            raise ValueError("Derived context mismatch")
        for contributor in d.inputs:
            visit(contributor)
        visiting.remove(key)
        visited.add(key)

    for key in derived:
        visit(key)
    for check in result.checks:
        if (check.case_id, check.line_id, check.participants) != (
            request.metadata.case_id,
            request.context.line_id,
            (request.metadata.case_id,),
        ):
            raise ValueError("Check scope mismatch")
        for reference in check.references:
            visit(reference)
    if len({c.check_id for c in result.checks}) != len(result.checks):
        raise ValueError("Duplicate check")
    if result.links.supplier_id not in (None, request.context.supplier_id) or (
        result.links.po_line_id not in (None, request.context.po_line_id)
    ):
        raise ValueError("Out-of-context link")
    expected = sample_checks(request, result.fields, result.links)
    if result.checks != expected["checks"] or result.lineage != expected["lineage"]:
        raise ValueError("Check or derived computation mismatch")
    if (
        result.analysis
        != sample_analysis(result.fields, result.links, result.checks)["analysis"]
    ):
        raise ValueError("Missing review blockers")
    if "demonstration_uses_stubs" not in result.warnings:
        raise ValueError("Missing stub limitation")
    validate_explanation(result.explanation, result.checks)
    if result.execution.steps != STEPS:
        raise ValueError("Incomplete stage execution")
    return result


def sample_checks(req, validated_fields, links):
    fields = {f.name: f for f in validated_fields}
    checks, lineage = [], []
    required = ("quantity", "unit_price", "line_amount")
    available = all(k in fields and fields[k].finding is None for k in required)
    values, references = (), ()
    result, category = "unable_to_evaluate", "input"
    if any(k in fields and fields[k].finding == "unsupported" for k in required):
        category = "unsupported"
    if available:
        with localcontext() as ctx:
            ctx.prec = 64
            amount = (
                Decimal(fields["quantity"].value) * Decimal(fields["unit_price"].value)
            ).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
        computed = format(amount, "f")
        derived_id = identity(req, "line_amount")
        lineage.append(
            Derived(
                reference_id=derived_id,
                snapshot_id=req.context.snapshot_id,
                batch_context_version=req.metadata.batch_context_version,
                rule_version=req.metadata.rule_version,
                operation="quantity_times_unit_price",
                value=computed,
                inputs=tuple(fields[k].reference_id for k in required[:2]),
            )
        )
        values = (computed, fields["line_amount"].value)
        references = (derived_id, fields["line_amount"].reference_id)
        result = "pass" if amount == Decimal(values[1]) else "fail"
        category = None if result == "pass" else "business"
    checks.append(
        Observation(
            check_id=identity(req, "arithmetic"),
            execution_state="completed",
            result=result,
            issue_category=category,
            failure_code=None,
            check_type="line_arithmetic",
            method="computed",
            case_id=req.metadata.case_id,
            line_id=req.context.line_id,
            participants=(req.metadata.case_id,),
            compared_values=values,
            references=references,
        )
    )
    po_present = links.po_line_id is not None
    checks.append(
        Observation(
            check_id=identity(req, "po"),
            execution_state="completed",
            result="pass" if po_present else "unable_to_evaluate",
            issue_category=None if po_present else "input",
            failure_code=None,
            check_type="po_compatibility",
            method="stub",
            case_id=req.metadata.case_id,
            line_id=req.context.line_id,
            participants=(req.metadata.case_id,),
            compared_values=(),
            references=(),
        )
    )
    return {"checks": tuple(checks), "lineage": tuple(lineage)}


def sample_analysis(validated_fields, links, checks):
    fields = {f.name: f for f in validated_fields}
    blockers = ["stub_observations_not_production_rules"]
    for name in FieldName.__args__:
        if name not in fields or fields[name].finding:
            blockers.append("invalid_or_missing:" + name)
    if not links.po_line_id:
        blockers.append("missing_po_link")
    if not links.supplier_id:
        blockers.append("missing_supplier_link")
    blockers.append("unconfirmed_stub_links")
    for check in checks:
        if check.result != "pass":
            blockers.append("check:" + check.check_type)
    return {"analysis": Analysis(review_blockers=tuple(blockers))}


class BusinessRunner:
    def __init__(self, provider=None, budget_factory=Budget):
        self.provider = provider if provider is not None else StubProvider()
        self.budget_factory = budget_factory
        graph = StateGraph(State)
        for name in STEPS:
            operation = getattr(self, name)

            async def node(state, operation=operation, name=name):
                state["budget"].remaining(name)
                try:
                    output = await operation(state)
                except ProcessingFailure:
                    raise
                except Exception as exc:
                    raise ProcessingFailure("business_execution_failed", name) from exc
                state["budget"].remaining(name)
                return {**output, "steps": (*state["steps"], name)}

            graph.add_node(name, node)
        graph.add_edge(START, STEPS[0])
        for before, after in zip(STEPS, STEPS[1:], strict=False):
            graph.add_edge(before, after)
        graph.add_edge(STEPS[-1], END)
        self.graph = graph.compile()

    async def resolve_evidence(self, state):
        async def operation():
            resolve(state["request"])

        await state["budget"].local("resolve_evidence", operation)
        return {}

    async def extract_fields(self, state):
        req = state["request"]
        extraction = await state["budget"].call(
            "extract",
            lambda timeout: self.provider.extract(req.sources, timeout),
            lambda response: validate_extraction(response, req),
        )
        return {"extraction": extraction}

    async def validate_and_correct(self, state):
        fields = []
        for field in state["extraction"].fields:
            value = typed_value(field.name, field.raw)
            finding = field_finding(field.name, field.raw)
            fields.append(
                ValidatedField(**field.model_dump(), value=value, finding=finding)
            )
        return {"fields": tuple(fields)}

    async def match_records(self, state):
        context = state["request"].context
        data = MatchInput(
            supplier_id=context.supplier_id, po_line_id=context.po_line_id
        )
        warnings = state["warnings"]
        try:

            def validated(response):
                response = Suggestion.model_validate(response)
                if response.supplier_id not in (None, data.supplier_id) or (
                    response.po_line_id not in (None, data.po_line_id)
                ):
                    raise ValueError("Out-of-context candidate")
                return response

            response = await state["budget"].call(
                "match",
                lambda timeout: self.provider.suggest(data, timeout),
                validated,
            )
        except ProcessingFailure as exc:
            state["budget"].remaining("match")
            response = Suggestion(supplier_id=None, po_line_id=None)
            warnings = (*warnings, "matching_unavailable:" + exc.code)
        return {"links": Link(**response.model_dump()), "warnings": warnings}

    async def run_checks(self, state):
        return sample_checks(state["request"], state["fields"], state["links"])

    async def build_analysis(self, state):
        return sample_analysis(state["fields"], state["links"], state["checks"])

    async def explain_or_fallback(self, state):
        claims = tuple(
            Claim(check_id=c.check_id, result=c.result) for c in state["checks"]
        )
        data = ExplainInput(claims=claims)
        try:
            explanation = await state["budget"].call(
                "explain",
                lambda timeout: self.provider.explain(data, timeout),
                lambda response: validate_explanation(response, state["checks"]),
            )
            return {"explanation": explanation}
        except ProcessingFailure as exc:
            state["budget"].remaining("explain")
            return {
                "explanation": Explanation(
                    claims=claims, method="deterministic_fallback"
                ),
                "warnings": (*state["warnings"], "explanation_fallback:" + exc.code),
            }

    async def validate_result(self, state):
        result = BusinessResult(
            metadata=state["request"].metadata,
            fields=state["fields"],
            links=state["links"],
            checks=state["checks"],
            analysis=state["analysis"],
            explanation=state["explanation"],
            lineage=state["lineage"],
            sources=state["request"].sources,
            warnings=state["warnings"],
            execution=Execution(
                attempt_id=state["attempt_id"],
                attempts=tuple(state["budget"].attempts),
                steps=(*state["steps"], "validate_result"),
            ),
        )
        return {"result": validate_result(result, state["request"])}

    async def arun(self, request: BusinessRequest) -> BusinessResult:
        # JSON roundtrip revalidates even a model_copy/model_construct caller.
        request = BusinessRequest.model_validate_json(request.model_dump_json())
        budget = self.budget_factory()
        stage = "execution"
        try:
            state = await self.graph.ainvoke(
                {
                    "request": request,
                    "budget": budget,
                    "attempt_id": str(uuid4()),
                    "steps": (),
                    "warnings": ("demonstration_uses_stubs",),
                }
            )
            stage = "validate_result"
            budget.remaining(stage)
            result = validate_result(state["result"], request)
            budget.remaining(stage)
            return result
        except Exception as exc:
            failure = (
                exc
                if isinstance(exc, ProcessingFailure)
                else ProcessingFailure("business_execution_failed", stage)
            )
            failure.attempts = tuple(budget.attempts)
            raise failure from exc

    def __call__(self, request: BusinessRequest) -> BusinessResult:
        return asyncio.run(self.arun(request))
