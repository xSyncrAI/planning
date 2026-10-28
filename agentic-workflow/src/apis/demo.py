"""Local synchronous diagnostic route; not the future durable jobs API."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from src.contracts.demo import DemoRequest, DemoResult
from src.workflows.demo import execute_demo

router = APIRouter(prefix="/internal/v1", tags=["demo"])


@router.post("/demo-runs", response_model=DemoResult)
def run_demo(payload: DemoRequest, request: Request):
    try:
        return execute_demo(payload, request.app.state.demo_runner)
    except Exception:
        return JSONResponse(
            status_code=500,
            content={
                "error": {
                    "code": "demo_execution_failed",
                    "request_id": str(payload.request_id),
                }
            },
        )
