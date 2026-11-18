"""Authored synthetic inputs; runtime never imports this module."""

import base64
import csv
import hashlib
import io
from uuid import UUID, uuid5

from src.contracts.extraction import Document, ExtractionRequest, Identity
from src.workflows.extraction_evidence import normalized
from src.workflows.extraction_values import SCHEMAS


def uid(name):
    return str(uuid5(UUID("00000000-0000-0000-0000-000000000001"), name))


def identity():
    return Identity(
        request_id=uid("request"),
        organization_id=uid("organization"),
        case_id=uid("case"),
        input_revision="1",
        batch_context_version="1",
        snapshot_id=uid("snapshot"),
    )


HEADER = dict(
    source_invoice_record_id="SIR-1",
    invoice_number="INV-1",
    supplier_id="SUP-1",
    supplier_name="Synthetic Supply",
    remit_to_address="12 Test Way",
    po_number="PO-1",
    invoice_date="2026-10-01",
    currency="USD",
    tax="0.00",
    shipping="0.00",
    discount="0.00",
    invoice_total="20.00",
)
LINE = dict(
    line_number="1",
    po_line_number="1",
    item_code="ITM-1",
    quantity="2",
    unit="EA",
    unit_price="10.0000",
    line_amount="20.00",
)


def csv_data(rows=None):
    out = io.StringIO(newline="")
    w = csv.DictWriter(out, SCHEMAS["invoice"])
    w.writeheader()
    w.writerows(rows or [{**HEADER, **LINE}])
    return out.getvalue().encode()


def document(data, profile="csv", name="invoice"):
    i = identity()
    doc = Document(
        document_id=uid(name),
        occurrence_id=uid(name + "-occurrence"),
        organization_id=i.organization_id,
        snapshot_id=i.snapshot_id,
        content_hash=hashlib.sha256(data).hexdigest(),
        profile=profile,
        content=base64.b64encode(data).decode()
        if profile == "pdf"
        else data.decode("utf-8"),
    )
    if profile in {"csv", "eml"}:
        count = (
            len(list(csv.reader(io.StringIO(data.decode())))) - 1
            if profile == "csv"
            else 1
        )
        records = normalized(
            doc, data, [uid(name + f"-record-{n}") for n in range(count)]
        )
        doc = doc.model_copy(update={"records": records})
    return doc


def request(data=None, profile="csv"):
    doc = document(data or csv_data(), profile)
    return ExtractionRequest(
        schema_version="extraction-v1",
        identity=identity(),
        invoice_document_id=doc.document_id,
        invoice_group="SIR-1" if profile == "csv" else None,
        documents=(doc,),
    )
