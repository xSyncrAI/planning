"""Complete frozen-registry PDF execution and provider-free durable replay."""

import asyncio

from src.contracts.business_transport import canonical
from src.contracts.business_v4 import BusinessResultV4
from src.contracts.explanation import ExplanationRequest
from src.contracts.extraction import ExtractionResult, Proposal, ProposalField
from src.contracts.reconciliation import Entry, ReconciliationRequest
from src.extraction_session import proposal, verify_record
from src.workflows.business_budget import Budget, ProcessingFailure
from src.workflows.business_pipeline import BusinessPipeline, project
from src.workflows.explanation import ExplanationRunner
from src.workflows.extraction import STEPS, ExtractionRunner, checked_fields
from src.workflows.matching import computed_result
from src.workflows.pdf_mapping import PdfMapping
from src.workflows.reconciliation import ReconciliationRunner


class RecordedExtractor:
    def __init__(self, records, dispatches=0):
        self.records = {str(r.document_id): r for r in records}
        if len(self.records) != len(records):
            raise ValueError("duplicate_pdf_extraction")
        self.dispatches = dispatches

    async def __call__(self, envelope, source):
        if str(source.document_id) not in self.records:
            raise ValueError("omitted_pdf_extraction")
        return verify_record(envelope, source, self.records[str(source.document_id)])


class FrozenReconciler(ReconciliationRunner):
    def __init__(self, expected):
        self.expected = expected
        super().__init__()

    async def verify_evidence(self, state):
        # These entries were constructed by replaying the complete durable set,
        # local validators and frozen corrections, never supplied by the child.
        if state["request"] != self.expected:
            raise ValueError("pdf_reconciliation_entry_mismatch")
        if (
            sum(
                len(c.candidate_ids)
                for e in state["request"].entries
                for c in e.matching_result.candidates
            )
            > 5000
        ):
            raise ValueError("aggregate_candidate_limit")
        return {}


class PdfPipeline(BusinessPipeline):
    def __init__(self, extractor, budget_factory=Budget, progress=None):
        self.extractor = extractor
        super().__init__(budget_factory=budget_factory, progress=progress)

    async def map_inputs(self, state):
        state["budget"].remaining("pdf_map_inputs")
        mapping = PdfMapping(state["envelope"])
        sources = sorted(mapping.pdf_sources.values(), key=lambda d: str(d.document_id))
        if isinstance(self.extractor, RecordedExtractor) and set(
            self.extractor.records
        ) != {str(d.document_id) for d in sources}:
            raise ValueError("pdf_extraction_set_mismatch")
        records = {}
        # Complete the shared set first, including terminal failures. No target-
        # only matching, registry omission or receipt-context splitting.
        for source in sources:
            records[str(source.document_id)] = verify_record(
                mapping.envelope, source, await self.extractor(mapping.envelope, source)
            )
        return dict(mapping=mapping, extractions=records)

    async def execute_entries(self, state):
        mapping, budget = state["mapping"], state["budget"]
        entries = []
        for member in sorted(
            mapping.envelope.context.registry, key=lambda m: m["case_id"]
        ):
            req = mapping.member(member)
            source = mapping.pdf_sources.get(member["source_record_id"])
            if source is None:
                extracted = await ExtractionRunner(budget_factory=lambda: budget).run(
                    req
                )
            else:
                record = state["extractions"][str(source.document_id)]
                original = (
                    proposal(mapping.envelope, source, record.fields)
                    if record.state == "completed"
                    else Proposal(
                        fields=tuple(
                            ProposalField(
                                field_path=p, raw=None, uncertain=False, references=()
                            )
                            for p in source.preparation.field_paths
                        )
                    )
                )
                doc = next(
                    d for d in req.documents if d.document_id == req.invoice_document_id
                )
                fields = checked_fields(req, original, doc, "openai")
                blockers = sorted(
                    {f.field_path + ":" + i.code for f in fields for i in f.findings}
                )
                if record.failure_code:
                    blockers.append(record.failure_code)
                extracted = ExtractionResult(
                    identity=req.identity,
                    fields=fields,
                    supporting_records=tuple(
                        r
                        for d in req.documents
                        for r in d.records
                        if d.document_id != req.invoice_document_id
                    ),
                    blockers=tuple(sorted(set(blockers))),
                    limitations=()
                    if record.state == "completed"
                    else (record.failure_code,),
                    parser_version=source.preparation.parser_version,
                    normalizer_versions=tuple(
                        sorted(
                            {
                                r.normalization_version
                                for d in req.documents
                                for r in d.records
                            }
                        )
                    ),
                    provider_records=(),
                    attempts=(),
                    steps=STEPS,
                )
            self.progress(
                "matching",
                "running",
                len(entries),
                len(mapping.envelope.context.registry),
                member["case_id"],
            )
            matching = mapping.matching(member, req, extracted)
            matched = computed_result(
                matching, extracted.fields, extracted.supporting_records
            )
            entries.append(
                Entry(
                    matching_request=matching,
                    matching_result=matched,
                    rejection=mapping.rejection(member),
                )
            )
            count, total = len(entries), len(mapping.envelope.context.registry)
            self.progress(
                "matching",
                "completed" if count == total else "running",
                count,
                total,
                member["case_id"],
            )
        env = mapping.envelope
        return dict(
            request=ReconciliationRequest(
                organization_id=str(env.request.organization_id),
                batch_id=str(env.request.batch_id),
                snapshot_id=str(env.request.snapshot_id),
                batch_context_version=env.request.context_generation,
                registry_complete=True,
                entries=tuple(entries),
            )
        )

    async def reconcile_explain(self, state):
        req, budget = state["request"], state["budget"]
        reconciler = FrozenReconciler(req)
        self.progress("reconciliation", "running", 0, 1)
        result = await reconciler.run(req, budget=budget)
        self.progress("reconciliation", "completed", 1, 1)
        self.progress("outcomes", "running", 0, 1)
        explanation = await ExplanationRunner(reconciliation=reconciler).run(
            ExplanationRequest(
                reconciliation_request=req, reconciliation_result=result
            ),
            budget=budget,
        )
        return dict(explanation=explanation)

    async def validate_output(self, state):
        result = project(
            state["mapping"],
            state["explanation"],
            provider_attempts=self.extractor.dispatches,
            extractions=list(state["extractions"].values()),
        )
        state["budget"].remaining("pdf_validate_output")
        self.progress("outcomes", "completed", 1, 1)
        return dict(result=result)

    async def run(self, envelope, *, budget=None):
        budget = budget or self.budget_factory()
        budget.deadline = min(
            budget.deadline,
            budget.clock()
            + envelope.request.configuration.extraction.limits.execution_seconds,
        )
        try:

            async def execute():
                state = await self.graph.ainvoke(dict(envelope=envelope, budget=budget))
                return BusinessResultV4.model_validate_json(canonical(state["result"]))

            return await budget.local("pdf_pipeline", execute)
        except ProcessingFailure:
            raise
        except Exception as exc:
            raise ProcessingFailure(
                "invalid_pdf_mapping_or_result", "pdf_pipeline"
            ) from exc

    def __call__(self, envelope):
        return asyncio.run(self.run(envelope))
