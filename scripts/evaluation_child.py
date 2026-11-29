"""064 observation-only bootstrap, mounted only by the disposable evaluator.

Record the actual reconciliation boundary: it contains the validated extraction
and matching observations used by both CSV and PDF pipelines. Original methods
and return values remain unchanged. No labels or expected states enter the child.
"""

import json
import os
import secrets

from src.durable_child import main
from src.workflows.business_pipeline import BusinessPipeline
from src.workflows.pdf_pipeline import PdfPipeline
from src.workflows.reconciliation import ReconciliationRunner

fd = os.open(
    "/tmp/evaluation-stage-" + secrets.token_hex(16) + ".jsonl",
    os.O_WRONLY | os.O_CREAT | os.O_EXCL,
    0o600,
)
transport_request_id = None


def record_identity():
    os.write(
        fd, (json.dumps({"transport_request_id": transport_request_id}) + "\n").encode()
    )


business_run = BusinessPipeline.run
pdf_run = PdfPipeline.run
reconcile = ReconciliationRunner.run


async def observed_business(self, envelope, *args, **kwargs):
    global transport_request_id
    transport_request_id = str(envelope.request.request_id)
    record_identity()
    return await business_run(self, envelope, *args, **kwargs)


async def observed_pdf(self, envelope, *args, **kwargs):
    global transport_request_id
    transport_request_id = str(envelope.request.request_id)
    record_identity()
    return await pdf_run(self, envelope, *args, **kwargs)


async def observed_reconciliation(self, request, *args, **kwargs):
    result = await reconcile(self, request, *args, **kwargs)
    data = (
        json.dumps(
            {
                "transport_request_id": transport_request_id,
                "request": request.model_dump(mode="json"),
                "request_json": request.model_dump_json(),
                "result": result.model_dump(mode="json"),
            },
            separators=(",", ":"),
        )
        + "\n"
    ).encode()
    if len(data) > 64 * 1024 * 1024:
        raise ValueError("evaluation_observation_capacity")
    view = memoryview(data)
    while view:
        view = view[os.write(fd, view) :]
    os.fsync(fd)
    return result


BusinessPipeline.run = observed_business
PdfPipeline.run = observed_pdf
ReconciliationRunner.run = observed_reconciliation
try:
    raise SystemExit(main())
finally:
    os.close(fd)
