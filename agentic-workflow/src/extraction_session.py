"""Credential-free verification of durable PDF proposals and immutable identity."""

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v4 import DocumentExtraction, extraction_profile
from src.contracts.extraction import Document, Proposal, ProposalField
from src.workflows.extraction import pdf_citation, verify_proposal


def document(envelope, source):
    return Document(
        document_id=str(source.document_id),
        occurrence_id=str(source.occurrence_id),
        organization_id=str(envelope.request.organization_id),
        snapshot_id=str(envelope.request.snapshot_id),
        content_hash=source.content_hash,
        profile="pdf",
        content=source.content,
    )


def proposal(envelope, source, fields):
    regions = {r.region: r.model_dump(mode="json") for r in source.preparation.regions}
    doc = document(envelope, source)
    value = Proposal(
        fields=tuple(
            ProposalField(
                field_path=f.field_path,
                raw=f.raw,
                uncertain=f.uncertain,
                references=tuple(
                    pdf_citation(doc, regions[s.region], s.start, s.end)
                    for s in f.spans
                ),
            )
            for f in fields
        )
    )
    return verify_proposal(value, doc, source.preparation.model_dump(mode="json"))


def verify_record(envelope, source, value):
    record = DocumentExtraction.model_validate_json(canonical(value))
    if (
        str(record.organization_id) != str(envelope.request.organization_id)
        or record.document_id != source.document_id
        or record.occurrence_id != source.occurrence_id
        or record.content_hash != source.content_hash
        or record.preparation_fingerprint != source.preparation_fingerprint
        or record.configuration_fingerprint
        != fingerprint(extraction_profile(envelope.request.configuration.extraction))
    ):
        raise ValueError("extraction_record_identity_mismatch")
    cfg = envelope.request.configuration.extraction
    if any(
        c.requested_model != cfg.model
        or (c.input_tokens is not None and c.input_tokens > cfg.limits.input_tokens)
        or (c.output_tokens is not None and c.output_tokens > cfg.limits.output_tokens)
        for c in record.calls
    ):
        raise ValueError("extraction_record_configuration_mismatch")
    if record.state == "completed":
        proposal(envelope, source, record.fields)
    return record
