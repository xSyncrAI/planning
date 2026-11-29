"""Bounded extraction graph. No application writes or clearance authority."""

import asyncio
from collections import Counter
from typing import TypedDict
from uuid import UUID, uuid5

from langgraph.graph import END, START, StateGraph

from src.contracts.extraction import (
    Citation,
    ExtractionAttempt,
    ExtractionRequest,
    ExtractionResult,
    Finding,
    Location,
    Proposal,
    ProposalField,
    ValidatedField,
)
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.extraction_evidence import resolve
from src.workflows.extraction_parser import parse
from src.workflows.extraction_values import GATE, STRUCTURAL, findings, validate

STEPS = ("resolve_snapshot", "extract_fields", "validate_correct", "validate_result")


class State(TypedDict):
    request: ExtractionRequest
    budget: Budget
    documents: dict
    parsed: dict | None
    proposal: Proposal
    fields: tuple
    result: ExtractionResult
    steps: tuple
    limitations: tuple


def pdf_citation(doc, region, start, end):
    return Citation(
        document_id=doc.document_id,
        occurrence_id=doc.occurrence_id,
        source_record_id=str(uuid5(UUID(doc.document_id), "pdf-invoice")),
        content_hash=doc.content_hash,
        location=Location(
            kind="pdf", page=1, region=region["region"], start=start, end=end
        ),
        text_raw=region["text"][start:end],
    )


def verify_proposal(proposal, doc, parsed):
    proposal = Proposal.model_validate(proposal)
    by_id = {r["region"]: r for r in parsed["regions"]}
    paths = [f.field_path for f in proposal.fields]
    if len(paths) != len(set(paths)) or set(paths) != set(parsed["field_paths"]):
        raise ValueError("invalid_fields")
    for field in proposal.fields:
        if field.raw is None:
            if field.references:
                raise ValueError("absent_with_citations")
            continue
        if (
            not field.references
            or " ".join(r.text_raw for r in field.references) != field.raw
        ):
            raise ValueError("unsupported_value")
        used = set()
        for ref in field.references:
            loc = ref.location
            r = by_id.get(loc.region)
            if r is None or r["field_path"] != field.field_path or loc.kind != "pdf":
                raise ValueError("unsupported_citation")
            if (loc.region, loc.start, loc.end) in used:
                raise ValueError("duplicate_citation")
            used.add((loc.region, loc.start, loc.end))
            if loc.end > len(r["text"]) or ref != pdf_citation(
                doc, r, loc.start, loc.end
            ):
                raise ValueError("unsupported_citation")
        # Partial numeric/identifier substrings must not hide digits or alter a value.
        expected = [r for r in parsed["regions"] if r["field_path"] == field.field_path]
        if tuple(
            (x.location.region, x.location.start, x.location.end)
            for x in field.references
        ) != tuple((r["region"], 0, len(r["text"])) for r in expected):
            raise ValueError("partial_value_citation")
    return proposal


def normalized_proposal(doc, group, *, proposal_type=Proposal):
    return proposal_type(
        fields=tuple(
            ProposalField(
                field_path=f"records.{row.source_record_id}.{name}",
                raw=raw if raw != "" else None,
                uncertain=False,
                references=tuple(r for r in row.references if r.location.column == name)
                if raw != ""
                else (),
            )
            for row in doc.records
            if row.kind == "invoice" and row.group == group
            for name, raw in row.fields.items()
        )
    )


def checked_fields(req, proposal, doc, method="scripted"):
    output = []
    paths = {f.field_path for f in proposal.fields}
    corrections = {c.field_path: c for c in req.corrections}
    if set(corrections) - paths:
        raise ValueError("unknown_correction_target")
    rows = {r.source_record_id: r for r in doc.records}
    for f in proposal.fields:
        name = f.field_path.rsplit(".", 1)[-1]
        _, cls, codes = validate(name, f.raw, formatted=doc.profile == "pdf")
        original = findings(name, f.raw, codes, f.field_path)
        if f.uncertain:
            original.append(
                dict(
                    field_path=f.field_path,
                    category="uncertainty",
                    code="uncertain_value",
                    raw_value=f.raw,
                )
            )
        if f.field_path.startswith("records."):
            row = rows[f.field_path.split(".")[1]]
            original.extend(
                {**i.model_dump(), "field_path": f.field_path}
                for i in row.findings
                if i.field_path in {name, "record"}
            )
        correction = corrections.get(f.field_path)
        raw = correction.replacement_raw if correction else f.raw
        val, status, codes = validate(
            name, raw, formatted=doc.profile == "pdf" and correction is None
        )
        effective = findings(name, raw, codes, f.field_path)
        if not correction and f.uncertain:
            effective.append(
                dict(
                    field_path=f.field_path,
                    category="uncertainty",
                    code="uncertain_value",
                    raw_value=f.raw,
                )
            )
            val = None
            status = "uncertain"
        # Corrections cannot erase unrelated structural conflicts or source keys.
        structural = [i for i in original if i["category"] == "structure"]
        if structural:
            effective.extend(structural)
            val = None
            status = "structure_conflict"
        if name in STRUCTURAL["invoice"] and status == "missing":
            effective.extend(
                findings(name, raw, ["missing_structural_field"], f.field_path)
            )
        if name in GATE and status != "present":
            effective.extend(
                findings(name, raw, ["required_field_blocked"], f.field_path)
            )
        output.append(
            ValidatedField(
                field_path=f.field_path,
                original=f,
                original_findings=tuple(Finding(**i) for i in original),
                value=val,
                status=status,
                findings=tuple(Finding(**i) for i in effective),
                correction=correction,
                method="correction"
                if correction
                else method
                if doc.profile == "pdf"
                else "normalized",
            )
        )
    # PDF repeated printed line numbers retain both technical lines.
    lines = [f for f in output if f.field_path.endswith(".line_number")]
    line_paths = {f.field_path for f in lines}
    counts = Counter(f.value for f in lines if f.value is not None)
    repeats = {number for number, count in counts.items() if count > 1}
    result = []
    for f in output:
        if f.field_path in line_paths and f.value in repeats:
            issue = Finding(
                field_path=f.field_path,
                category="structure",
                code="repeated_line_number",
                raw_value=f.original.raw,
            )
            f = ValidatedField(
                **{
                    **f.model_dump(),
                    "original": f.original,
                    "original_findings": f.original_findings,
                    "correction": f.correction,
                    "findings": (*f.findings, issue),
                    "status": "structure_conflict",
                }
            )
        result.append(f)
    return tuple(result)


class ExtractionRunner:
    def __init__(self, provider=None, parser=parse, budget_factory=Budget):
        self.provider = provider
        self.parser = parser
        self.budget_factory = budget_factory
        g = StateGraph(State)
        for name in STEPS:
            g.add_node(name, getattr(self, name))
        g.add_edge(START, STEPS[0])
        for a, b in zip(STEPS, STEPS[1:], strict=False):
            g.add_edge(a, b)
        g.add_edge(STEPS[-1], END)
        self.graph = g.compile()

    async def resolve_snapshot(self, state):
        async def operation():
            docs = resolve(state["request"])
            doc, data = docs[state["request"].invoice_document_id]
            if doc.profile not in {"csv", "pdf"}:
                return dict(
                    documents=docs,
                    parsed=None,
                    limitations=("unsupported_layout",),
                    steps=("resolve_snapshot",),
                )
            parsed = (
                await self.parser(
                    data, min(15, state["budget"].remaining("resolve_snapshot"))
                )
                if doc.profile == "pdf"
                else None
            )
            return dict(
                documents=docs,
                parsed=parsed,
                limitations=(),
                steps=("resolve_snapshot",),
            )

        try:
            return await state["budget"].local("resolve_snapshot", operation)
        except ValueError as e:
            if str(e) == "unsupported_layout":
                return dict(
                    documents=resolve(state["request"]),
                    parsed=None,
                    limitations=("unsupported_layout",),
                    steps=("resolve_snapshot",),
                )
            if str(e) in {
                "parser_platform_unsupported",
                "parser_resource_limit",
                "parser_failed",
            }:
                raise ProcessingFailure(str(e), "resolve_snapshot") from e
            raise

    async def extract_fields(self, state):
        req = state["request"]
        doc = state["documents"][req.invoice_document_id][0]
        if state["limitations"]:
            proposal = Proposal(fields=())
        elif doc.profile == "csv":
            proposal = normalized_proposal(doc, req.invoice_group)
        else:
            if self.provider is None:
                raise ProcessingFailure("provider_selection_required", "extract")
            if hasattr(self.provider, "preflight"):
                try:
                    self.provider.preflight(state["parsed"])
                except ValueError as e:
                    if str(e) == "extraction_input_limit":
                        return dict(
                            proposal=Proposal(fields=()),
                            limitations=("extraction_input_limit",),
                            steps=(*state["steps"], "extract_fields"),
                        )
                    raise
            proposal = await state["budget"].call(
                "extract",
                lambda timeout: self.provider.extract(doc, state["parsed"], timeout),
                lambda p: verify_proposal(p, doc, state["parsed"]),
            )
        return dict(proposal=proposal, steps=(*state["steps"], "extract_fields"))

    async def validate_correct(self, state):
        req = state["request"]
        doc = state["documents"][req.invoice_document_id][0]
        return dict(
            fields=checked_fields(
                req,
                state["proposal"],
                doc,
                getattr(self.provider, "method", "scripted"),
            ),
            steps=(*state["steps"], "validate_correct"),
        )

    def annotate_attempts(self, budget):
        records = getattr(self.provider, "records", ())
        for i, record in enumerate(records):
            if i < len(budget.attempts):
                budget.attempts[i] = budget.attempts[i].model_copy(
                    update={
                        "model_version": record.returned_model,
                        "prompt_version": record.prompt_version,
                    }
                )

    async def validate_result(self, state):
        self.annotate_attempts(state["budget"])
        req = state["request"]
        state["budget"].remaining("validate_result")
        fields = state["fields"]
        blockers = tuple(
            sorted({f.field_path + ":" + i.code for f in fields for i in f.findings})
        )
        result = ExtractionResult(
            identity=req.identity,
            fields=fields,
            supporting_records=tuple(
                r
                for d, _ in state["documents"].values()
                for r in d.records
                if d.document_id != req.invoice_document_id
            ),
            blockers=blockers or state["limitations"],
            limitations=state["limitations"],
            parser_version=state["parsed"]["parser_version"]
            if state["parsed"]
            else None,
            normalizer_versions=tuple(
                sorted(
                    {
                        r.normalization_version
                        for d, _ in state["documents"].values()
                        for r in d.records
                    }
                )
            ),
            provider_records=tuple(getattr(self.provider, "records", ())),
            attempts=tuple(state["budget"].attempts),
            steps=(*state["steps"], "validate_result"),
        )
        # Revalidate the entire boundary, including frozen identity and exact fields.
        result = ExtractionResult.model_validate_json(result.model_dump_json())
        if result.identity != req.identity:
            raise ValueError("identity_mismatch")
        state["budget"].remaining("validate_result")
        return dict(result=result, steps=result.steps)

    async def run(self, request):
        req = ExtractionRequest.model_validate_json(request.model_dump_json())
        budget = self.budget_factory()
        if hasattr(self.provider, "records"):
            self.provider.records.clear()
        method = getattr(self.provider, "method", None)
        budget.attempt_factory = lambda **kw: ExtractionAttempt(
            **kw,
            # Attribute the selected real provider; anything else is a stub.
            provider=method if method in {"openai", "anthropic"} else "scripted",
            requested_model=getattr(
                getattr(self.provider, "settings", None), "model", None
            ),
            model_version=None,
            prompt_version=getattr(self.provider, "prompt_version", None),
        )
        try:
            state = await self.graph.ainvoke(
                dict(request=req, budget=budget, steps=(), limitations=())
            )
            budget.remaining("validate_result")
            result = ExtractionResult.model_validate_json(
                state["result"].model_dump_json()
            )
            if result.identity != req.identity:
                raise ProcessingFailure("identity_mismatch", "validate_result")
            return result
        except ProcessingFailure as e:
            self.annotate_attempts(budget)
            e.attempts = tuple(budget.attempts)
            raise
        except Exception as e:
            failure = ProcessingFailure(
                "invalid_extraction_input_or_result", "extraction"
            )
            self.annotate_attempts(budget)
            failure.attempts = tuple(budget.attempts)
            raise failure from e

    def __call__(self, request):
        return asyncio.run(self.run(request))
