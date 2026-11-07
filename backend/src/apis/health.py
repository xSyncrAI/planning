"""Process health endpoints; no external services are connected yet."""

from typing import Literal

from fastapi import APIRouter
from pydantic import BaseModel

from src.access_policy import InfrastructureRoute

router = APIRouter(route_class=InfrastructureRoute, tags=["health"])


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"


@router.get("/health", response_model=HealthResponse)
@router.get("/health/live", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse()
