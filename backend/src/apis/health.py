"""Process liveness and independent validation dependency readiness."""

from typing import Literal

from fastapi import APIRouter, Request
from pydantic import BaseModel
from starlette.responses import JSONResponse

from src.access_policy import InfrastructureRoute

router = APIRouter(route_class=InfrastructureRoute, tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/health", response_model=HealthResponse)
@router.get("/health/live", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()


class ValidationReadiness(BaseModel):
    status: Literal[
        "disabled", "starting", "ready", "scanner_unavailable", "dependency_unavailable"
    ]


@router.get(
    "/health/validation",
    response_model=ValidationReadiness,
    responses={503: {"model": ValidationReadiness}},
)
def validation_readiness(request: Request):
    if not request.app.state.settings.validation_enabled:
        return JSONResponse(
            {"status": "disabled"}, headers={"Cache-Control": "no-store"}
        )
    validator = getattr(request.app.state, "validator", None)
    status = validator.status if validator else "starting"
    return JSONResponse(
        {"status": status},
        status_code=200 if status == "ready" else 503,
        headers={"Cache-Control": "no-store"},
    )


class NormalizationReadiness(BaseModel):
    status: Literal["disabled", "starting", "ready", "dependency_unavailable"]


@router.get(
    "/health/normalization",
    response_model=NormalizationReadiness,
    responses={503: {"model": NormalizationReadiness}},
)
def normalization_readiness(request: Request):
    normalizer = getattr(request.app.state, "normalizer", None)
    enabled = request.app.state.settings.normalization_enabled
    status = (
        (normalizer.status if normalizer else "starting") if enabled else "disabled"
    )
    return JSONResponse(
        {"status": status},
        status_code=200 if status in {"disabled", "ready"} else 503,
        headers={"Cache-Control": "no-store"},
    )
