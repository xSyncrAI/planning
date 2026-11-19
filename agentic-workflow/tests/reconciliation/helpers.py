"""Synthetic batch assembly using only runtime evidence."""

from src.contracts.extraction import ExtractionRequest
from src.contracts.reconciliation import Entry, ReconciliationRequest
from src.workflows.extraction import ExtractionRunner
from src.workflows.matching import MatchingRunner
from tests.extraction.helpers import HEADER, LINE, csv_data, document, identity, uid
from tests.matching.helpers import PO, RECEIPT, SUPPLIER, reference_document, wrap


def batch(
    invoices=None,
    *,
    pos=None,
    receipts=None,
    suppliers=None,
    complete=True,
    rejections=None,
):
    invoices = invoices or [[{**HEADER, **LINE}]]
    refs = tuple(
        reference_document(k, rows)
        for k, rows in (
            ("supplier", suppliers if suppliers is not None else [SUPPLIER]),
            ("po", pos if pos is not None else [PO]),
            ("receipt", receipts if receipts is not None else [RECEIPT]),
        )
        if rows
    )
    entries = []
    for n, rows in enumerate(invoices):
        i = identity().model_copy(
            update={
                "case_id": uid("case-" + str(n)),
                "request_id": uid("request-" + str(n)),
            }
        )
        doc = document(csv_data(rows), name="invoice-" + str(n))
        req = ExtractionRequest(
            schema_version="extraction-v1",
            identity=i,
            invoice_document_id=doc.document_id,
            invoice_group=rows[0]["source_invoice_record_id"],
            documents=(doc, *refs),
        )
        matching = wrap(req, ExtractionRunner()(req))
        entries.append(
            Entry(
                matching_request=matching,
                matching_result=MatchingRunner()(matching),
                rejection=(rejections or {}).get(n),
            )
        )
    i = identity()
    return ReconciliationRequest(
        organization_id=i.organization_id,
        batch_id=uid("batch"),
        snapshot_id=i.snapshot_id,
        batch_context_version="1",
        registry_complete=complete,
        entries=tuple(entries),
    )


def find(result, typ, scope=None):
    return [
        c
        for c in result.checks
        if c.check_type == typ and (scope is None or c.scope == scope)
    ]


def invoice(**kwargs):
    return [{**HEADER, **LINE, **kwargs}]
