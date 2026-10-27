"""FastAPI application factory."""

from fastapi import FastAPI

from src.apis.health import router
from src.config import Settings


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()
    app = FastAPI(title=settings.app_name, version="0.1.0", debug=settings.debug)
    app.state.settings = settings
    app.include_router(router)
    return app
