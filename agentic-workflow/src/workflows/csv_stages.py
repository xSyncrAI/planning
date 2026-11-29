"""Source-replayed compact CSV stages, with one shared reference set.

No provider credentials, application writes, eval labels or authority inference.
Provider investigations are separately verified against the frozen supervisor.
"""

from decimal import Inexact, localcontext
from types import SimpleNamespace

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.csv_stages import (
    CsvEvidence,
    CsvExtractionRequest,
    CsvExtractionResult,
    CsvMatchingResult,
    CsvObservation,
    CsvProposal,
    CsvReconciliationRequest,
    CsvReconciliationResult,
    CsvReferences,
    bounded,
)
from src.contracts.matching import Completeness
from src.matching_session import verify_record
from src.workflows.business_budget import Budget
from src.workflows.extraction import checked_fields, normalized_proposal
from src.workflows.extraction_evidence import normalized
from src.workflows.matching import computed_result
from src.workflows.matching_references import build_references
from src.workflows.matching_tools import EvidenceTools
from src.workflows.packs.procure_to_pay.rules import Engine


class CsvStageSession:
    def __init__(self, evidence, *, budget=None):
        self.budget = budget or Budget()
        self.evidence = CsvEvidence.model_validate_json(canonical(evidence))
        self.digest = fingerprint(self.evidence)
        self.documents = {d.document_id: d for d in self.evidence.documents}
        self.members = {m.identity.case_id: m for m in self.evidence.members}
        # Reconstruct normalized values and citations from the original bytes,
        # rather than accepting a matching hash as proof of their meaning.
        for doc in self.evidence.documents:
            self.budget.remaining("csv_source_replay")
            actual = normalized(
                doc, doc.content.encode(), [r.source_record_id for r in doc.records]
            )
            if actual != doc.records:
                raise ValueError("csv_normalization_mismatch")
        self.supporting = tuple(
            r for d in self.evidence.documents for r in d.records if r.kind != "invoice"
        )
        references, receipts = build_references(self.supporting, self.evidence.bindings)
        self.references = CsvReferences(
            evidence_fingerprint=self.digest, references=references, receipts=receipts
        )
        self.reference_digest = fingerprint(self.references)

    def request(self, case_id):
        member = self.members[case_id]
        return CsvExtractionRequest(
            identity=member.identity,
            evidence_fingerprint=self.digest,
            invoice_document_id=member.invoice_document_id,
            invoice_group=member.invoice_group,
            corrections=member.corrections,
        )

    def extract(self, request):
        request = CsvExtractionRequest.model_validate_json(canonical(request))
        request.verify_evidence(self.evidence, digest=self.digest)
        self.budget.remaining("csv_extract")
        document = self.documents[request.invoice_document_id]
        proposal = normalized_proposal(
            document, request.invoice_group, proposal_type=CsvProposal
        )
        fields = checked_fields(request, proposal, document, "normalized")
        result = CsvExtractionResult(
            identity=request.identity,
            evidence_fingerprint=self.digest,
            fields=fields,
            blockers=tuple(
                sorted(
                    {
                        f.field_path + ":" + issue.code
                        for f in fields
                        for issue in f.findings
                    }
                )
            ),
        )
        bounded(result)
        self.budget.remaining("csv_extract")
        return result

    def matching_request(self, request, extraction):
        member = self.members[request.identity.case_id]
        return SimpleNamespace(
            schema_version="csv-matching-v2",
            extraction_request=SimpleNamespace(
                **request.model_dump(exclude={"identity", "corrections"}),
                identity=request.identity,
                corrections=request.corrections,
                documents=self.evidence.documents,
            ),
            extraction_result=extraction,
            context=Completeness(
                identity=request.identity,
                batch_id=self.evidence.batch_id,
                suppliers=self.evidence.suppliers_complete,
                purchase_orders=self.evidence.purchase_orders_complete,
                receipts=self.evidence.receipts_complete,
            ),
            bindings=self.evidence.bindings,
            confirmations=member.confirmations,
        )

    def computed(self, request, extraction):
        return computed_result(
            self.matching_request(request, extraction),
            extraction.fields,
            self.supporting,
        )

    def observe(self, case_id, *, investigation=None):
        request = self.request(case_id)
        extraction = self.extract(request)
        computed = self.computed(request, extraction)
        # References are represented only by one shared fingerprint on the wire.
        values = computed.model_dump(
            exclude={"schema_version", "references", "receipts", "steps", "attempts"}
        )
        values["reference_fingerprint"] = self.reference_digest
        values["investigation"] = (
            investigation.model_dump(mode="json") if investigation is not None else None
        )
        matching = CsvMatchingResult.model_validate_json(canonical(values))
        result = CsvObservation(
            request=request,
            extraction=extraction,
            matching=matching,
            rejection=self.members[case_id].rejection,
        )
        return result

    def verify(self, supplied, *, envelope=None):
        supplied = CsvObservation.model_validate_json(canonical(supplied))
        case_id = supplied.request.identity.case_id
        if case_id not in self.members or supplied.request != self.request(case_id):
            raise ValueError("csv_foreign_observation")
        expected = self.observe(case_id)
        investigation = supplied.matching.investigation
        if investigation is not None:
            if envelope is None:
                raise ValueError("csv_investigation_context_required")
            tools = csv_tools(self, expected.request, expected.extraction)
            verify_record(tools, envelope, investigation)
        # Hypotheses never change authoritative matching or deterministic rules.
        # The investigation is retained separately as advisory evidence.
        actual = supplied.matching.model_dump(exclude={"investigation"})
        if (
            supplied.extraction != expected.extraction
            or supplied.rejection != expected.rejection
            or actual != expected.matching.model_dump(exclude={"investigation"})
        ):
            raise ValueError("csv_observation_replay_mismatch")
        self.budget.remaining("csv_matching_replay")
        return supplied

    def reconciliation(self, observations, *, envelopes=None):
        verified = tuple(
            self.verify(o, envelope=(envelopes or {}).get(o.request.identity.case_id))
            for o in observations
        )
        return CsvReconciliationRequest(
            evidence=self.evidence, references=self.references, observations=verified
        )


def csv_tools(session, request, extraction):
    computed = session.computed(request, extraction)
    unresolved = {
        (link.relation, link.source): {}
        for link in computed.links
        if not link.confirmed
    }
    digest = fingerprint(
        dict(
            schema_version="csv-matching-view-v2",
            evidence=session.digest,
            case=request.identity.case_id,
            matching=computed.model_dump(mode="json"),
        )
    )
    if not unresolved:
        return SimpleNamespace(
            identity=request.identity, relations={}, fingerprint=digest, source={}
        )
    try:
        return EvidenceTools(session.matching_request(request, extraction), computed)
    except ValueError as exc:
        if str(exc) != "matching_view_capacity_exceeded":
            raise
        return SimpleNamespace(
            identity=request.identity,
            relations=unresolved,
            fingerprint=digest,
            source={},
            failure="matching_provider_input_capacity_exceeded",
        )


class CsvEngine(Engine):
    """Reuse the exact rule arithmetic through an explicit compact context view."""

    def evidence(self, fields=(), refs=(), links=()):
        basis = super().evidence(fields, refs, links)
        if len(basis) <= 16:
            return basis
        # A shared DAG node retains every source dependency once. Checks and
        # comparisons reference it instead of repeating thousands of source IDs.
        return (self.node("derived", parents=basis, value="csv-evidence-set-v2"),)

    def __init__(self, request, session, budget):
        self.compact = request
        entries = []
        for member in request.observations:
            matching_request = session.matching_request(
                member.request, member.extraction
            )
            # The rule engine reads the shared reference set through this view;
            # serialized context below contains that set only once.
            matched = SimpleNamespace(
                **member.matching.model_dump(
                    exclude={
                        "identity",
                        "links",
                        "candidates",
                        "confirmations",
                        "suggestions",
                        "investigation",
                    }
                ),
                identity=member.matching.identity,
                links=member.matching.links,
                candidates=member.matching.candidates,
                confirmations=member.matching.confirmations,
                suggestions=member.matching.suggestions,
                references=request.references.references,
                receipts=request.references.receipts,
            )
            entries.append(
                SimpleNamespace(
                    matching_request=matching_request,
                    matching_result=matched,
                    rejection=member.rejection,
                )
            )
        view = SimpleNamespace(
            entries=tuple(entries),
            organization_id=request.evidence.organization_id,
            batch_id=request.evidence.batch_id,
            snapshot_id=request.evidence.snapshot_id,
            batch_context_version=request.evidence.context_generation,
            registry_complete=True,
            model_dump_json=request.model_dump_json,
        )
        super().__init__(view, budget)

    def run(self):
        self.budget.remaining("csv_reconcile")
        with localcontext() as context:
            context.prec = 64
            context.traps[Inexact] = True
            self.invoice_checks()
            self.shared_checks()
            self.duplicates()
        result = CsvReconciliationResult(
            organization_id=self.request.organization_id,
            batch_id=self.request.batch_id,
            snapshot_id=self.request.snapshot_id,
            context_generation=self.request.batch_context_version,
            request_fingerprint=fingerprint(self.compact),
            checks=tuple(sorted(self.checks, key=lambda c: c.id)),
            provenance=tuple(self.nodes[key] for key in sorted(self.nodes)),
            blockers=tuple(
                sorted(
                    {
                        c.check_type + ":" + c.subject
                        for c in self.checks
                        if c.result != "pass"
                    }
                )
            ),
            case_blockers={
                member.request.identity.case_id: tuple(
                    sorted(
                        set(
                            (
                                *member.extraction.blockers,
                                *member.matching.blockers,
                                *(
                                    c.check_type + ":" + c.subject
                                    for c in self.checks
                                    if c.result != "pass"
                                    and any(
                                        p.case_id == member.request.identity.case_id
                                        for p in c.participants
                                    )
                                ),
                            )
                        )
                    )
                )
                for member in self.compact.observations
            },
            investigations=tuple(
                member.matching.investigation
                for member in self.compact.observations
                if member.matching.investigation is not None
            ),
            case_ids=tuple(
                sorted(
                    member.request.identity.case_id
                    for member in self.compact.observations
                )
            ),
        )
        bounded(result)
        self.budget.remaining("csv_reconcile")
        return result


def reconcile(request, *, budget=None, supplied_result=None, envelopes=None):
    budget = budget or Budget()
    request = CsvReconciliationRequest.model_validate_json(canonical(request))
    session = CsvStageSession(request.evidence, budget=budget)
    if request.references != session.references:
        raise ValueError("csv_reference_replay_mismatch")
    for member in request.observations:
        session.verify(
            member, envelope=(envelopes or {}).get(member.request.identity.case_id)
        )
    result = CsvEngine(request, session, budget).run()
    if supplied_result is not None:
        actual = CsvReconciliationResult.model_validate_json(canonical(supplied_result))
        if actual != result:
            raise ValueError("csv_reconciliation_replay_mismatch")
    return result
