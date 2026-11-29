"""Owner-authorized live batch usage; never exposes provider responses."""

import asyncio

import httpx
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from src import intake
from src.apis.intake import ERRORS
from src.authorization import AccessDenied, OwnerRouter
from src.contracts.usage import BatchUsage
from src.sync_store import secret

router = OwnerRouter(
    prefix="/api/v1/organizations/{organization_id}/batches", tags=["AI usage"]
)


async def transfer(request, run, scope):
    org, batch = scope
    settings = request.app.state.settings
    if not settings.usage_service_secret_file:
        raise AccessDenied(503, "dependency_unavailable")
    try:
        credential = await run_in_threadpool(secret, settings.usage_service_secret_file)
        async with asyncio.timeout(10):
            async with request.app.state.workflow_client.stream(
                "GET",
                f"/internal/v1/organizations/{org}/batches/{batch}/ai-usage",
                headers={"Authorization": "Bearer " + credential},
            ) as response:
                if response.status_code != 200:
                    raise AccessDenied(503, "dependency_unavailable")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    data.extend(chunk)
                    if len(data) > 8192:
                        raise AccessDenied(503, "dependency_unavailable")
        value = BatchUsage.model_validate_json(data)
        if str(value.organization_id) != str(org) or str(value.batch_id) != str(batch):
            raise AccessDenied(503, "dependency_unavailable")
    except (httpx.HTTPError, TimeoutError, ValidationError, OSError, ValueError):
        raise AccessDenied(503, "dependency_unavailable") from None
    await run(lambda c, p: intake.batch(c, p, batch, lock=False))
    return value.model_dump(mode="json")


@router.operation(
    "/{batch_id}/ai-usage",
    permission="read",
    methods=["GET"],
    transfer=transfer,
    response_model=BatchUsage,
    responses=ERRORS,
)
def usage(request, c, p):
    row = intake.batch(c, p, request.path_params["batch_id"], lock=False)
    return p.organization_id, row["id"]
