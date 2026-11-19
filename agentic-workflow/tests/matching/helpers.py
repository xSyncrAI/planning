"""Synthetic authoring only; not imported by runtime matching."""

import csv
import io

from src.contracts.matching import Binding, Completeness, MatchingRequest
from src.workflows.extraction import ExtractionRunner
from src.workflows.extraction_values import SCHEMAS
from tests.extraction.helpers import HEADER, LINE, csv_data, document, request, uid

SUPPLIER = dict(
    supplier_id="SUP-1",
    supplier_name="Synthetic Supply",
    email_domain="",
    remit_to_address="12 Test Way",
)
PO = dict(
    po_number="PO-1",
    supplier_id="SUP-1",
    po_date="2026-10-01",
    currency="USD",
    po_line_number="1",
    item_code="ITM-1",
    description="",
    ordered_quantity="10",
    unit="EA",
    unit_price="10",
)
RECEIPT = dict(
    receipt_id="RCV-1",
    receipt_line_id="1",
    receipt_date="2026-10-02",
    supplier_id="SUP-1",
    po_number="PO-1",
    po_line_number="1",
    item_code="ITM-1",
    received_quantity="10",
    unit="EA",
)


def reference_document(kind, rows):
    out = io.StringIO(newline="")
    writer = csv.DictWriter(out, SCHEMAS[kind])
    writer.writeheader()
    writer.writerows(rows)
    return document(out.getvalue().encode(), name=kind)


def make_request(invoice=None, suppliers=None, pos=None, receipts=None):
    req = request(csv_data(invoice or [{**HEADER, **LINE}]))
    docs = tuple(
        reference_document(k, rows)
        for k, rows in (
            ("supplier", suppliers if suppliers is not None else [SUPPLIER]),
            ("po", pos if pos is not None else [PO]),
            ("receipt", receipts if receipts is not None else [RECEIPT]),
        )
        if rows
    )
    req = req.model_copy(update={"documents": (*req.documents, *docs)})
    return wrap(req, ExtractionRunner()(req))


def wrap(req, result):
    return MatchingRequest(
        extraction_request=req,
        extraction_result=result,
        context=Completeness(
            identity=req.identity,
            batch_id=uid("batch"),
            suppliers=True,
            purchase_orders=True,
            receipts=True,
        ),
        bindings=tuple(
            Binding(
                source_record_id=r.source_record_id,
                record_id=uid("app-" + r.source_record_id),
            )
            for d in req.documents
            for r in d.records
            if r.kind in {"supplier", "po", "receipt"}
        ),
    )
