"""Bounded, correlated diagnostic calls to the independent workflow service."""

import asyncio
from collections.abc import Callable
from contextlib import AbstractAsyncContextManager

import httpx
from pydantic import ValidationError

from src.contracts.demo import DemoRequest, DemoResult

MAX_RESPONSE_BYTES = 64 * 1024
Deadline = Callable[[float], AbstractAsyncContextManager]


class WorkflowFailure(Exception):
    def __init__(self, status: int, code: str):
        self.status = status
        self.code = code
        super().__init__(code)


async def execute_demo(
    payload: DemoRequest,
    client: httpx.AsyncClient,
    timeout: float,
    deadline: Deadline = asyncio.timeout,
    *,
    correlation_id: str | None = None,
) -> DemoResult:
    try:
        async with deadline(timeout):
            async with client.stream(
                "POST",
                "/internal/v1/demo-runs",
                json=payload.model_dump(mode="json"),
                headers={"X-Correlation-ID": correlation_id}
                if correlation_id
                else None,
            ) as response:
                if response.status_code != 200:
                    raise WorkflowFailure(502, "workflow_failed")
                data = bytearray()
                async for chunk in response.aiter_bytes():
                    if len(data) + len(chunk) > MAX_RESPONSE_BYTES:
                        raise WorkflowFailure(502, "workflow_invalid_response")
                    data.extend(chunk)
                try:
                    result = DemoResult.model_validate_json(data)
                except (ValidationError, ValueError):
                    raise WorkflowFailure(502, "workflow_invalid_response") from None
                if (
                    result.request_id != payload.request_id
                    or result.normalized_message != " ".join(payload.message.split())
                ):
                    raise WorkflowFailure(502, "workflow_invalid_response")
                return result
    except (httpx.TimeoutException, TimeoutError):
        raise WorkflowFailure(504, "workflow_timeout") from None
    except httpx.DecodingError:
        raise WorkflowFailure(502, "workflow_invalid_response") from None
    except httpx.RequestError:
        raise WorkflowFailure(503, "workflow_unavailable") from None
