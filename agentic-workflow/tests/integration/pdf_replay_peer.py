"""Synthetic prior records for application acceptance tests, never paid evidence."""

import asyncio
import sys
from decimal import ROUND_CEILING, Decimal
from uuid import uuid5

from src.contracts.business_transport import fingerprint
from src.contracts.business_v4 import (
    BusinessSubmissionV4,
    DocumentExtraction,
    extraction_profile,
)
from src.workflows.pdf_pipeline import PdfPipeline, RecordedExtractor


def records(envelope):
    cfg = envelope.request.configuration.extraction
    cost = (
        (
            Decimal(cfg.limits.input_tokens) * Decimal(cfg.input_usd_per_million)
            + Decimal(cfg.limits.output_tokens) * Decimal(cfg.output_usd_per_million)
        )
        / 1000000
    ).quantize(Decimal(".000000001"), rounding=ROUND_CEILING)
    return [
        DocumentExtraction(
            id=uuid5(envelope.request.extraction_generation, str(doc.document_id)),
            organization_id=envelope.request.organization_id,
            document_id=doc.document_id,
            occurrence_id=doc.occurrence_id,
            content_hash=doc.content_hash,
            preparation_fingerprint=doc.preparation_fingerprint,
            configuration_fingerprint=fingerprint(extraction_profile(cfg)),
            generation=envelope.request.extraction_generation,
            state="completed",
            failure_code=None,
            fields=[
                dict(
                    field_path=path,
                    raw=" ".join(
                        r.text for r in doc.preparation.regions if r.field_path == path
                    )
                    or None,
                    uncertain=False,
                    spans=[
                        dict(region=r.region, start=0, end=len(r.text))
                        for r in doc.preparation.regions
                        if r.field_path == path
                    ],
                )
                for path in doc.preparation.field_paths
            ],
            calls=[
                dict(
                    ordinal=1,
                    outcome="completed",
                    requested_model=cfg.model,
                    returned_model=cfg.model,
                    input_tokens=100,
                    output_tokens=100,
                    reserved_usd=str(cost),
                    timeout_seconds=None,
                    latency_seconds=None,
                )
            ],
        )
        for doc in envelope.documents
        if doc.profile == "pdf"
    ]


async def main():
    envelope = BusinessSubmissionV4.model_validate_json(sys.stdin.buffer.read())
    output = await PdfPipeline(RecordedExtractor(records(envelope))).run(envelope)
    assert output.provider_attempts == 0
    print(output.model_dump_json())


if __name__ == "__main__":
    asyncio.run(main())
