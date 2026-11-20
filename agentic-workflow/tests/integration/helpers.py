"""Author application-shaped synthetic envelopes independently from the adapter."""

from src.contracts.business_transport import canonical, fingerprint
from src.contracts.business_v2 import BusinessSubmissionV2
from tests.extraction.helpers import uid
from tests.matching.helpers import make_request

DEFINITION = {
    "rule_version": "fixture-v0.1-zero-v1",
    "currency": "USD",
    "units": ["EA", "BOX"],
    "quantity_tolerance": "0",
    "price_tolerance": "0",
    "amount_tolerance": "0",
    "money_rounding": "ROUND_HALF_UP",
    "missing_values": "unknown",
    "receipt_allocation": "none",
}


def envelope(**kwargs):
    matching = make_request(**kwargs)
    identity = matching.context.identity
    documents, references, line_sources = [], [], []
    bindings = {b.source_record_id: b.record_id for b in matching.bindings}
    members = {}
    for doc in matching.extraction_request.documents:
        parents, rows, citations = {}, [], []
        for record in doc.records:
            parent = uid(doc.document_id + str(record.group))
            parents[parent] = dict(
                id=parent,
                document_id=doc.document_id,
                organization_id=identity.organization_id,
                record_kind=record.kind,
                source_record_id=record.group,
            )
            rows.append(
                dict(
                    id=record.source_record_id,
                    source_record_id=parent,
                    organization_id=identity.organization_id,
                    record_number=record.record,
                    fields_raw=record.fields,
                )
            )
            citations.extend(
                dict(
                    document_id=doc.document_id,
                    occurrence_id=doc.occurrence_id,
                    organization_id=identity.organization_id,
                    normalization_id=uid(doc.document_id + "normalization"),
                    source_row_id=record.source_record_id,
                    location=r.location.model_dump(exclude_none=True),
                    text_raw=r.text_raw,
                )
                for r in record.references
            )
            if record.kind == "invoice":
                if parent not in members:
                    members[parent] = dict(
                        case_id=identity.case_id
                        if not members
                        else uid("case:" + parent),
                        source_record_id=parent,
                        input_revision="1",
                        revision_id=uid("revision"),
                        rejected_at=None,
                        header=dict(
                            record.values, classifications=record.classifications
                        ),
                        lines=[],
                    )
                member = members[parent]
                line = uid(record.source_record_id + "line")
                member["lines"].append(
                    dict(
                        record.values,
                        line_id=line,
                        classifications=record.classifications,
                    )
                )
                line_sources.append(
                    dict(
                        case_id=member["case_id"],
                        line_id=line,
                        source_row_id=record.source_record_id,
                    )
                )
            elif record.kind in {"supplier", "po", "receipt"}:
                references.append(
                    dict(
                        record.values,
                        id=bindings[record.source_record_id],
                        source_record_id=parent,
                        source_row_id=record.source_record_id,
                        po_version_id=uid("po-version")
                        if record.kind == "po"
                        else None,
                    )
                )
        documents.append(
            dict(
                document_id=doc.document_id,
                occurrence_id=doc.occurrence_id,
                content_hash=doc.content_hash,
                normalization_id=uid(doc.document_id + "normalization"),
                profile=doc.profile,
                content=doc.content,
                source_records=list(parents.values()),
                source_rows=rows,
                normalization_references=citations,
            )
        )
    member = next(iter(members.values()))
    context = dict(
        schema_version="application-analysis-v1",
        context_generation="1",
        registry=list(members.values()),
        reference_records=references,
        receipts=[r for r in references if "received_quantity" in r],
        links=[],
        findings=[],
        provenance=[],
        completeness=dict(
            included_document_ids=[d["document_id"] for d in documents],
            evidence=[
                {
                    k: d[k]
                    for k in (
                        "document_id",
                        "occurrence_id",
                        "content_hash",
                        "normalization_id",
                    )
                }
                for d in documents
            ],
        ),
    )
    configuration = dict(
        business_pack_id="procure_to_pay",
        pack_version="fixture-v0.1",
        rule_set_id=uid("rules"),
        schema_version="application-analysis-v1",
        evaluator_version="fixture-v0.1-zero-v1",
        definition_fingerprint=fingerprint(DEFINITION),
    )
    request = dict(
        schema_version="application-analysis-v1",
        request_id=identity.request_id,
        organization_id=identity.organization_id,
        case_id=identity.case_id,
        batch_id=matching.context.batch_id,
        case_revision_id=member["revision_id"],
        input_revision="1",
        expected_case_version="1",
        snapshot_id=identity.snapshot_id,
        snapshot_analysis_id=uid("snapshot-analysis"),
        context_generation="1",
        configuration=configuration,
        rule_definition=DEFINITION,
        case_input=member,
        context_fingerprint=fingerprint(context),
    )
    return BusinessSubmissionV2.model_validate_json(
        canonical(
            dict(
                request=request,
                request_fingerprint=fingerprint(request),
                context=context,
                documents=documents,
                corrections=[],
                line_sources=line_sources,
            )
        )
    )
