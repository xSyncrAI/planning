"""Application-owned route for local three-service diagnostics."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from src.clients.workflow import WorkflowFailure, execute_demo
from src.contracts.demo import DemoRequest, DemoResult

router = APIRouter(prefix="/api/v1", tags=["development diagnostics"])


@router.post("/demo-runs", response_model=DemoResult)
async def run_demo(payload: DemoRequest, request: Request):
    try:
        return await execute_demo(
            payload,
            request.app.state.workflow_client,
            request.app.state.settings.workflow_timeout_seconds,
        )
    except WorkflowFailure as error:
        return JSONResponse(
            status_code=error.status,
            content={
                "error": {"code": error.code, "request_id": str(payload.request_id)}
            },
        )
