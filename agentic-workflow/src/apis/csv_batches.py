"""Authenticated additive large-CSV transport; no browser/provider access."""

from uuid import UUID

from fastapi import APIRouter, Request
from starlette.concurrency import run_in_threadpool

from src.apis.durable import authorize, failure
from src.contracts.business_transport import MAX_INPUT, fingerprint
from src.contracts.large_csv import (
    BatchCapability,
    BatchSnapshot,
    CsvBatchAcceptance,
    CsvBatchSummary,
    CsvOutcomeStatus,
)
from src.large_csv_store import CsvStore

router = APIRouter(tags=["large CSV workflow"])


def queue(request):
    store = request.app.state.durable_store
    return CsvStore(store) if store is not None else None


@router.get("/internal/v1/csv-capability", response_model=BatchCapability)
async def capability(request: Request):
    denied = await authorize(request)
    if denied is not None:
        return denied
    current = queue(request)
    available = False
    if request.app.state.settings.csv_enabled and current is not None:
        try:
            available = await run_in_threadpool(current.ready)
        except Exception:
            available = False
    return BatchCapability(available=available)


@router.post(
    "/internal/v1/csv-batches", response_model=CsvBatchAcceptance, status_code=202
)
async def submit(request: Request):
    denied = await authorize(request)
    if denied is not None:
        return denied
    current = queue(request)
    if (
        not request.app.state.settings.csv_enabled
        or current is None
        or not await run_in_threadpool(current.ready)
    ):
        return failure(request, "csv_executor_unavailable", 503)
    raw = bytearray()
    async for part in request.stream():
        raw.extend(part)
        if len(raw) > MAX_INPUT:
            return failure(request, "request_too_large", 413)
    try:
        snapshot = BatchSnapshot.model_validate_json(raw)
        parent = await run_in_threadpool(current.enqueue, snapshot)
        return CsvBatchAcceptance(id=parent, snapshot_fingerprint=fingerprint(snapshot))
    except (ValueError, TypeError, KeyError):
        return failure(request, "invalid_csv_snapshot", 422)


@router.get(
    "/internal/v1/csv-batches/{organization_id}/{parent_id}",
    response_model=CsvBatchSummary,
)
async def status(request: Request, organization_id: UUID, parent_id: UUID):
    denied = await authorize(request)
    if denied is not None:
        return denied
    current = queue(request)
    if current is None:
        return failure(request, "csv_executor_unavailable", 503)
    result = await run_in_threadpool(current.summary, organization_id, parent_id)
    if result is None:
        return failure(request, "not_found", 404)
    from src.contracts.business_transport import canonical

    return CsvBatchSummary.model_validate_json(canonical(result))


@router.get(
    "/internal/v1/csv-batches/{organization_id}/{parent_id}/outcome",
    response_model=CsvOutcomeStatus,
)
async def outcome(request: Request, organization_id: UUID, parent_id: UUID):
    denied = await authorize(request)
    if denied is not None:
        return denied
    current = queue(request)
    if current is None:
        return failure(request, "csv_executor_unavailable", 503)
    result = await run_in_threadpool(current.outcome, organization_id, parent_id)
    if result is None:
        return failure(request, "not_found", 404)
    # JSON-mode validation admits wire UUIDs while retaining strict scalars.
    from src.contracts.business_transport import canonical

    return CsvOutcomeStatus.model_validate_json(canonical(result))
