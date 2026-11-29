"""Validate frozen application lineage before entering compact CSV stages."""

from types import SimpleNamespace

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.csv_stages import CsvEvidence, CsvMemberInput, CsvProposal
from src.contracts.large_csv import BatchSnapshot
from src.workflows.application_mapping import ApplicationMapping
from src.workflows.extraction import checked_fields, normalized_proposal


class CsvApplicationMapping(ApplicationMapping):
    @staticmethod
    def validated_envelope(value):
        parent = BatchSnapshot.model_validate_json(canonical(value))
        return SimpleNamespace(
            transport_version=parent.transport_version,
            request=parent.requests[0],
            requests=parent.requests,
            context=parent.context,
            documents=parent.documents,
            corrections=parent.corrections,
            line_sources=parent.line_sources,
            parent=parent,
        )

    def extraction_view(self, **values):
        # Local source-verifier view only. Shared documents are validated once
        # by the CSV boundary, rather than revalidating all references per case.
        return SimpleNamespace(**values)

    def matching_view(self, **values):
        return SimpleNamespace(**values)

    def case_envelope(self, case):
        request = next(r for r in self.envelope.requests if str(r.case_id) == case)
        return SimpleNamespace(
            request=request,
            context=self.envelope.context,
            documents=self.envelope.documents,
            corrections=self.envelope.corrections,
            line_sources=self.envelope.line_sources,
            transport_version="durable-csv-batch-v1",
        )


def stage_evidence(snapshot):
    mapping = CsvApplicationMapping(snapshot)
    parent = mapping.envelope.parent
    members = []
    for member in parent.context.registry:
        request = mapping.member(member)
        document = next(
            d for d in mapping.documents if d.document_id == request.invoice_document_id
        )
        proposal = normalized_proposal(
            document, request.invoice_group, proposal_type=CsvProposal
        )
        fields = checked_fields(request, proposal, document, "normalized")
        # Checked fields already retain their validated source and authority.
        # The lineage helper consumes them locally; no legacy wire execution.
        extraction = SimpleNamespace(fields=fields)
        matched_request = mapping.matching(member, request, extraction)
        members.append(
            CsvMemberInput(
                identity=request.identity,
                invoice_document_id=request.invoice_document_id,
                invoice_group=request.invoice_group,
                corrections=request.corrections,
                confirmations=matched_request.confirmations,
                rejection=mapping.rejection(member),
            )
        )
    evidence = CsvEvidence(
        organization_id=str(parent.organization_id),
        batch_id=str(parent.batch_id),
        snapshot_id=str(parent.snapshot_id),
        context_generation=parent.context_generation,
        configuration=parent.configuration,
        rule_definition=parent.requests[0].rule_definition,
        members=tuple(members),
        documents=tuple(mapping.documents),
        bindings=tuple(sorted(mapping.bindings, key=lambda b: b.source_record_id)),
        suppliers_complete=True,
        purchase_orders_complete=True,
        receipts_complete=True,
    )
    if (
        evidence.configuration != parent.configuration
        or fingerprint(evidence.rule_definition)
        != parent.configuration.definition_fingerprint
    ):
        raise ValueError("csv_parent_configuration_mismatch")
    return mapping, evidence
