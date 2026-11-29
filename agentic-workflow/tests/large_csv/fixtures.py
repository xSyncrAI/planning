"""Authored public CSV stage inputs. Runtime never imports test expectations."""

from uuid import UUID

from src.contracts.business_transport import fingerprint
from src.contracts.business_v3 import BusinessConfigurationV3
from src.contracts.csv_stages import CsvEvidence, CsvMemberInput
from src.contracts.matching import Binding
from tests.extraction.helpers import (
    HEADER,
    LINE,
    csv_data,
    identity,
    uid,
)
from tests.extraction.helpers import (
    document as make_document,
)
from tests.matching.helpers import PO, RECEIPT, SUPPLIER, reference_document


def evidence(count=100, *, lines=1, duplicate=False, shared=False, ambiguous=False):
    invoices, suppliers, orders, receipts = [], [], [], []
    if lines > 1:
        count = 1
    supplier_count = min(count, 10)
    for i in range(supplier_count):
        suppliers.append(
            {
                **SUPPLIER,
                "supplier_id": f"SUP-{i + 1}",
                "supplier_name": f"Synthetic Supply {i + 1}",
            }
        )
    for i in range(count):
        supplier = suppliers[i % supplier_count]
        group = f"SIR-{i + 1}"
        po = "PO-SHARED" if shared else f"PO-{i + 1}"
        item = "ITEM-SHARED" if shared else f"ITEM-{i + 1}"
        charged = "12" if lines == 1 and (i + 1) % 10 == 0 else "10"
        quantity = "40" if shared else "1" if lines > 1 else "2"
        total = str(lines * int(quantity) * int(charged))
        for j in range(lines):
            invoices.append(
                {
                    **HEADER,
                    **LINE,
                    "source_invoice_record_id": group,
                    "invoice_number": "INV-DUPLICATE" if duplicate else f"INV-{i + 1}",
                    "supplier_id": supplier["supplier_id"],
                    "supplier_name": supplier["supplier_name"],
                    "po_number": po,
                    "invoice_total": total,
                    "line_number": str(j + 1),
                    "item_code": item,
                    "quantity": quantity,
                    "unit_price": charged,
                    "line_amount": str(int(quantity) * int(charged)),
                }
            )
        if not shared or i == 0:
            orders.append(
                {
                    **PO,
                    "po_number": po,
                    "supplier_id": supplier["supplier_id"],
                    "item_code": item,
                    "ordered_quantity": "100" if shared else str(lines * int(quantity)),
                }
            )
            receipts.append(
                {
                    **RECEIPT,
                    "receipt_id": f"R-{i + 1}",
                    "po_number": po,
                    "supplier_id": supplier["supplier_id"],
                    "item_code": item,
                    "received_quantity": "50" if shared else str(lines * int(quantity)),
                }
            )
    if ambiguous:
        invoices[0]["supplier_id"] = "ALIAS"
    if duplicate or shared:
        # The cross-case tests use one confirmed supplier for all invoices.
        for row in invoices:
            row["supplier_id"] = suppliers[0]["supplier_id"]
            row["supplier_name"] = suppliers[0]["supplier_name"]
        for row in orders + receipts:
            row["supplier_id"] = suppliers[0]["supplier_id"]
    invoice = make_document(csv_data(invoices), name="large-invoice")
    docs = (
        invoice,
        reference_document("supplier", suppliers),
        reference_document("po", orders),
        reference_document("receipt", receipts),
    )
    members = tuple(
        CsvMemberInput(
            identity=identity().model_copy(
                update=dict(
                    case_id=uid(f"large-case-{i}"), request_id=uid(f"large-request-{i}")
                )
            ),
            invoice_document_id=invoice.document_id,
            invoice_group=f"SIR-{i + 1}",
        )
        for i in range(count)
    )
    cfg = BusinessConfigurationV3(
        business_pack_id="procure_to_pay",
        pack_version="fixture-v0.1",
        rule_set_id=UUID(uid("large-rule")),
        schema_version="application-analysis-v1",
        evaluator_version="fixture-v0.1-zero-v1",
        definition_fingerprint=fingerprint({}),
    )
    return CsvEvidence(
        organization_id=identity().organization_id,
        batch_id=uid("batch"),
        snapshot_id=identity().snapshot_id,
        context_generation="1",
        configuration=cfg,
        rule_definition={},
        members=members,
        documents=docs,
        bindings=tuple(
            Binding(
                source_record_id=r.source_record_id,
                record_id=uid("app-" + r.source_record_id),
            )
            for d in docs
            for r in d.records
            if r.kind != "invoice"
        ),
        suppliers_complete=True,
        purchase_orders_complete=True,
        receipts_complete=True,
    )


def parent_snapshot(source):
    """Assemble the same normalized lineage shape supplied by app sync freeze."""
    from src.contracts.business_transport import canonical
    from src.contracts.large_csv import BatchSnapshot

    docs = []
    registry = []
    sources = []
    references = []
    for document in source.documents:
        normalization = uid(document.document_id + "-normalization")
        records = {}
        rows = []
        citations = []
        for record in document.records:
            logical = uid(document.document_id + "-logical-" + str(record.group))
            records.setdefault(
                logical,
                dict(
                    id=logical,
                    document_id=document.document_id,
                    record_kind=record.kind,
                    source_record_id=record.group,
                ),
            )
            rows.append(
                dict(
                    id=record.source_record_id,
                    source_record_id=logical,
                    record_number=record.record,
                    fields_raw=record.fields,
                    organization_id=source.organization_id,
                )
            )
            for ref in record.references:
                citations.append(
                    dict(
                        document_id=document.document_id,
                        organization_id=source.organization_id,
                        normalization_id=normalization,
                        source_row_id=record.source_record_id,
                        location=ref.location.model_dump(exclude_none=True),
                        text_raw=ref.text_raw,
                    )
                )
            if record.kind != "invoice":
                references.append(
                    dict(
                        **record.values,
                        id=uid("app-" + record.source_record_id),
                        source_record_id=logical,
                        source_row_id=record.source_record_id,
                        organization_id=source.organization_id,
                    )
                )
        docs.append(
            dict(
                document_id=document.document_id,
                occurrence_id=document.occurrence_id,
                content_hash=document.content_hash,
                normalization_id=normalization,
                profile="csv",
                content=document.content,
                source_records=list(records.values()),
                source_rows=rows,
                normalization_references=citations,
            )
        )
        if document.records[0].kind == "invoice":
            for member in source.members:
                selected = [
                    r for r in document.records if r.group == member.invoice_group
                ]
                lines = []
                for row in selected:
                    line_id = uid("line-" + row.source_record_id)
                    lines.append(
                        dict(
                            row.values,
                            classifications=row.classifications,
                            line_id=line_id,
                        )
                    )
                    sources.append(
                        dict(
                            case_id=member.identity.case_id,
                            line_id=line_id,
                            source_row_id=row.source_record_id,
                        )
                    )
                logical = uid(document.document_id + "-logical-" + member.invoice_group)
                registry.append(
                    dict(
                        case_id=member.identity.case_id,
                        revision_id=uid("revision-" + member.identity.case_id),
                        input_revision="1",
                        source_record_id=logical,
                        rejected_at=None,
                        header=dict(
                            selected[0].values,
                            classifications=selected[0].classifications,
                        ),
                        lines=lines,
                    )
                )
    context = dict(
        schema_version="application-analysis-v1",
        context_generation="1",
        registry=registry,
        reference_records=references,
        receipts=[],
        links=[],
        findings=[],
        provenance=[],
        completeness=dict(
            evidence=[
                {
                    k: d[k]
                    for k in (
                        "document_id",
                        "occurrence_id",
                        "normalization_id",
                        "content_hash",
                    )
                }
                for d in docs
            ],
            included_document_ids=[d["document_id"] for d in docs],
        ),
    )
    requests = []
    for member in registry:
        requests.append(
            dict(
                schema_version="application-analysis-v1",
                request_id=uid("app-request-" + member["case_id"]),
                organization_id=source.organization_id,
                case_id=member["case_id"],
                batch_id=source.batch_id,
                case_revision_id=member["revision_id"],
                input_revision="1",
                expected_case_version="1",
                snapshot_id=source.snapshot_id,
                snapshot_analysis_id=uid("analysis-snapshot"),
                context_generation="1",
                configuration=source.configuration.model_dump(mode="json"),
                rule_definition=source.rule_definition,
                case_input=member,
                context_fingerprint=fingerprint(context),
            )
        )
    value = dict(
        snapshot_id=source.snapshot_id,
        organization_id=source.organization_id,
        batch_id=source.batch_id,
        context_generation="1",
        configuration=source.configuration.model_dump(mode="json"),
        requests=requests,
        context=context,
        documents=docs,
        corrections=[],
        line_sources=sources,
    )
    return BatchSnapshot.model_validate_json(canonical(value))
