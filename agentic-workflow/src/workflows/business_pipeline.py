"""Application-backed 046–049 graph. No database, providers or business writes."""

import asyncio
from typing import TypedDict
from uuid import uuid5

from langgraph.graph import END, START, StateGraph

from src.contracts.business_transport import canonical, fingerprint, shared_check_id
from src.contracts.business_v2 import BusinessResultV2
from src.contracts.business_v3 import BusinessResultV3
from src.contracts.business_v4 import BusinessResultV4, extraction_check_scope
from src.contracts.explanation import ExplanationRequest
from src.contracts.reconciliation import Entry, ReconciliationRequest
from src.workflows.application_mapping import ApplicationMapping
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.explanation import ExplanationRunner
from src.workflows.explanation_facts import sentence
from src.workflows.extraction import ExtractionRunner
from src.workflows.matching import MatchingRunner
from src.workflows.reconciliation import ReconciliationRunner


class State(TypedDict):
    envelope: object
    budget: Budget
    mapping: ApplicationMapping
    request: ReconciliationRequest
    explanation: object
    investigations: list
    extractions: dict
    result: BusinessResultV2


def project(
    mapping, explanation, investigations=None, provider_attempts=0, extractions=None
):
    env = mapping.envelope
    req = env.request
    result = explanation.reconciliation
    check_scope = (
        extraction_check_scope(req.snapshot_id, extractions)
        if extractions is not None
        else req.snapshot_id
    )
    checks, ids = [], {}
    rendered = []
    for check in result.checks:
        identifier = (
            shared_check_id(
                check_scope,
                req.configuration.rule_set_id,
                check.check_type,
                check.subject,
            )
            if check.scope == "po_line"
            else uuid5(
                check_scope,
                canonical(
                    {
                        "rule": str(req.configuration.rule_set_id),
                        "scope": check.scope,
                        "subject": check.subject,
                        "type": check.check_type,
                    }
                ),
            )
        )
        ids[check.id] = str(identifier)
        participants = []
        normalized = []
        for p in check.participants:
            line = mapping.line_id(p.case_id, p.line) if p.line else None
            if p.line and line is None:
                raise ValueError("unmapped_check_participant")
            participants.append(dict(case_id=p.case_id, line_id=line, role=p.role))
            normalized.append(p.model_copy(update={"line": line}))
        checks.append(
            dict(
                id=str(identifier),
                check_type=check.check_type,
                scope=check.scope,
                subject=check.subject,
                participants=participants,
                execution_state=check.execution_state,
                result=check.result,
                issue_category=check.issue_category,
                compared=check.compared,
                provenance_ids=list(check.references),
                codes=list(check.codes),
                applicability=check.applicability,
                tolerance=check.tolerance,
            )
        )
        rendered.append(
            dict(
                check_id=str(identifier),
                sentence=sentence(
                    check.model_copy(update={"participants": tuple(normalized)})
                ),
                provenance_ids=list(check.references),
            )
        )
    provenance = []
    for node in result.provenance:
        data = node.model_dump(mode="json")
        if node.kind == "source" and env.transport_version == "durable-business-v4":
            source = next(
                (
                    d
                    for d in env.documents
                    if str(d.document_id) == data["citation"]["document_id"]
                    and d.profile == "pdf"
                ),
                None,
            )
            if source is not None:
                data["citation"]["source_record_id"] = source.source_records[0]["id"]
        if node.kind == "context":
            # The application checks this context binding independently.
            data["value"] = req.context_fingerprint
        elif node.kind in {"correction", "confirmation"}:
            data["authority_id"] = mapping.authorities[node.authority_id]
        provenance.append(data)
    case_findings = {
        e.identity.case_id: [
            str(c["id"])
            for c in checks
            if any(p["case_id"] == e.identity.case_id for p in c["participants"])
        ]
        for e in result.registry
    }
    blockers = {}
    for e in result.registry:
        # Retain case-specific uncertainty without blocking unrelated passing cases.
        blockers[e.identity.case_id] = sorted(
            set(
                (
                    *e.extraction.blockers,
                    *e.matching.blockers,
                    *(
                        c["check_type"] + ":" + c["subject"]
                        for c in checks
                        if c["result"] != "pass"
                        and any(
                            p["case_id"] == e.identity.case_id
                            for p in c["participants"]
                        )
                    ),
                )
            )
        )
    assisted = env.transport_version == "durable-business-v3"
    extra = (
        dict(
            transport_version="durable-business-v3",
            mapping_version="application-source-v3",
            execution_kind="assisted-business",
            investigations=[r.model_dump(mode="json") for r in investigations],
            model_version=req.configuration.matching.model,
            prompt_version=req.configuration.matching.prompt_version
            if req.configuration.matching.mode == "openai"
            else None,
            provider_attempts=provider_attempts,
        )
        if assisted
        else {}
    )
    pdf = env.transport_version == "durable-business-v4"
    if pdf:
        extra = dict(
            transport_version="durable-business-v4",
            mapping_version="application-source-v4",
            execution_kind="live-pdf-extraction",
            extractions=[r.model_dump(mode="json") for r in extractions],
            model_version=req.configuration.extraction.model,
            prompt_version=req.configuration.extraction.prompt_version,
            provider_attempts=provider_attempts,
        )
    return (
        BusinessResultV4 if pdf else BusinessResultV3 if assisted else BusinessResultV2
    ).model_validate_json(
        canonical(
            dict(
                graph_version="business-pipeline-v3"
                if pdf
                else "business-pipeline-v2"
                if assisted
                else "business-pipeline-v1",
                **{
                    k: str(getattr(req, k))
                    for k in (
                        "request_id",
                        "organization_id",
                        "batch_id",
                        "case_id",
                        "case_revision_id",
                        "input_revision",
                        "expected_case_version",
                        "snapshot_id",
                        "context_generation",
                    )
                },
                request_fingerprint=env.request_fingerprint,
                envelope_fingerprint=fingerprint(env),
                configuration=req.configuration.model_dump(mode="json"),
                checks=checks,
                provenance=provenance,
                explanations=rendered,
                notices=[n.model_dump(mode="json") for n in explanation.notices],
                selected_ids=[
                    ids[c.id]
                    for c in sorted(
                        result.checks,
                        key=lambda c: (
                            {"fail": 0, "unable_to_evaluate": 1, "pass": 2}[c.result],
                            c.id,
                        ),
                    )
                ],
                case_findings=case_findings,
                blockers=blockers,
                **extra,
            )
        )
    )


class BusinessPipeline:
    def __init__(self, budget_factory=Budget, investigator=None, progress=None):
        self.progress = progress or (lambda *args: None)
        self.budget_factory = budget_factory
        self.investigator = investigator
        graph = StateGraph(State)
        steps = (
            "map_inputs",
            "execute_entries",
            "reconcile_explain",
            "validate_output",
        )
        for step in steps:
            graph.add_node(step, getattr(self, step))
        graph.add_edge(START, steps[0])
        for before, after in zip(steps, steps[1:], strict=False):
            graph.add_edge(before, after)
        graph.add_edge(steps[-1], END)
        self.graph = graph.compile()

    async def map_inputs(self, state):
        state["budget"].remaining("map_inputs")
        return dict(mapping=ApplicationMapping(state["envelope"]))

    async def execute_entries(self, state):
        mapping, budget = state["mapping"], state["budget"]
        entries = []
        investigations = []
        for member in sorted(
            mapping.envelope.context.registry, key=lambda m: m["case_id"]
        ):
            self.progress(
                "extraction",
                "running",
                len(entries),
                len(mapping.envelope.context.registry),
                member["case_id"],
            )
            request = mapping.member(member)
            extracted = await ExtractionRunner(budget_factory=lambda: budget).run(
                request
            )
            count, total = len(entries) + 1, len(mapping.envelope.context.registry)
            self.progress(
                "extraction",
                "completed" if count == total else "running",
                count,
                total,
                member["case_id"],
            )
            self.progress("matching", "running", len(entries), total, member["case_id"])
            matching = mapping.matching(member, request, extracted)
            matched = await MatchingRunner().run(matching, budget=budget)
            if mapping.envelope.transport_version == "durable-business-v3":
                from src.matching_session import nonparticipating
                from src.workflows.matching_tools import EvidenceTools

                tools = EvidenceTools(matching, matched)
                record = (
                    await self.investigator(tools, mapping.envelope, budget)
                    if self.investigator is not None
                    else nonparticipating(tools, mapping.envelope)
                )
                investigations.append(record)
            entries.append(
                Entry(
                    matching_request=matching,
                    matching_result=matched,
                    rejection=mapping.rejection(member),
                )
            )
            self.progress(
                "matching",
                "completed" if len(entries) == total else "running",
                len(entries),
                total,
                member["case_id"],
            )
        env = mapping.envelope
        return dict(
            investigations=investigations,
            request=ReconciliationRequest(
                organization_id=str(env.request.organization_id),
                batch_id=str(env.request.batch_id),
                snapshot_id=str(env.request.snapshot_id),
                batch_context_version=env.request.context_generation,
                registry_complete=True,
                entries=tuple(entries),
            ),
        )

    async def reconcile_explain(self, state):
        request, budget = state["request"], state["budget"]
        self.progress("reconciliation", "running", 0, 1)
        reconciled = await ReconciliationRunner().run(request, budget=budget)
        self.progress("reconciliation", "completed", 1, 1)
        self.progress("outcomes", "running", 0, 1)
        explained = await ExplanationRunner().run(
            ExplanationRequest(
                reconciliation_request=request,
                reconciliation_result=reconciled,
            ),
            budget=budget,
        )
        return dict(explanation=explained)

    async def validate_output(self, state):
        result = project(
            state["mapping"],
            state["explanation"],
            state.get("investigations"),
            getattr(self.investigator, "dispatches", state["budget"].live_attempts),
        )
        state["budget"].remaining("validate_output")
        self.progress("outcomes", "completed", 1, 1)
        return dict(result=result)

    async def run(self, envelope, *, budget=None):
        budget = budget or self.budget_factory()
        if envelope.transport_version == "durable-business-v3":
            budget.provider_limit = (
                envelope.request.configuration.matching.limits.batch_requests
            )
        try:

            async def execute():
                output = await self.graph.ainvoke(
                    dict(envelope=envelope, budget=budget)
                )
                budget.remaining("serialization")
                model = (
                    BusinessResultV3
                    if envelope.transport_version == "durable-business-v3"
                    else BusinessResultV2
                )
                return model.model_validate_json(output["result"].model_dump_json())

            return await budget.local("business_pipeline", execute)
        except ProcessingFailure:
            raise
        except Exception as exc:
            raise ProcessingFailure(
                "invalid_business_mapping_or_result", "business_pipeline"
            ) from exc

    def __call__(self, envelope):
        return asyncio.run(self.run(envelope))
