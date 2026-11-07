"""Application-owned route for local three-service diagnostics."""

from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from src.access_policy import DiagnosticRoute
from src.clients.workflow import WorkflowFailure, execute_demo
from src.contracts.demo import (
    DEMO_RESULT_EXAMPLE,
    DemoRequest,
    DemoResult,
    FailureResponse,
)

router = APIRouter(
    route_class=DiagnosticRoute, prefix="/api/v1", tags=["development diagnostics"]
)


@router.post(
    "/demo-runs",
    response_model=DemoResult,
    responses={
        200: {"content": {"application/json": {"example": DEMO_RESULT_EXAMPLE}}},
        502: {
            "model": FailureResponse[
                Literal["workflow_failed", "workflow_invalid_response"]
            ]
        },
        503: {"model": FailureResponse[Literal["workflow_unavailable"]]},
        504: {"model": FailureResponse[Literal["workflow_timeout"]]},
    },
)
async def run_demo(payload: DemoRequest, request: Request):
    try:
        return await execute_demo(
            payload,
            request.app.state.workflow_client,
            request.app.state.settings.workflow_timeout_seconds,
            correlation_id=request.state.correlation_id,
        )
    except WorkflowFailure as error:
        return JSONResponse(
            status_code=error.status,
            content={
                "error": {"code": error.code, "request_id": str(payload.request_id)}
            },
        )
