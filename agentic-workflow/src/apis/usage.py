"""Service-authenticated, read-only usage totals from the provider ledgers."""

from uuid import UUID

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from src.apis.durable import authorize, failure
from src.contracts.business_transport import canonical
from src.contracts.usage import BatchUsage

router = APIRouter(tags=["AI usage"])


@router.get(
    "/internal/v1/organizations/{organization_id}/batches/{batch_id}/ai-usage",
    response_model=BatchUsage,
)
async def usage(request: Request, organization_id: UUID, batch_id: UUID):
    denied = await authorize(request)
    if denied is not None:
        return denied
    store = request.app.state.durable_store
    try:
        value = await run_in_threadpool(
            store.operation,
            "SELECT workflow.batch_usage(:org,:batch)",
            org=organization_id,
            batch=batch_id,
        )
        return BatchUsage.model_validate_json(canonical(value))
    except Exception:
        return failure(request, "usage_unavailable", 503)
