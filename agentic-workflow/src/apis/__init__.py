"""Workflow application factory, independent of the application API."""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from src.apis.business_runs import router as business_router
from src.apis.csv_batches import router as csv_router
from src.apis.demo import router as demo_router
from src.apis.durable import router as durable_router
from src.apis.health import router as health_router
from src.apis.usage import router as usage_router
from src.config import Settings
from src.http_contracts import install_http_contracts
from src.workflows.demo import DemoRunner, Runner


def create_app(
    settings: Settings | None = None, runner: Runner | None = None
) -> FastAPI:
    settings = settings if settings is not None else Settings()
    store = None
    secret = None
    if settings.durable_enabled:
        from src.durable_config import database_file, service_secret
        from src.durable_store import DurableStore

        secret = service_secret(settings.service_secret_file)
        store = DurableStore(database_file(settings.database_file))

    @asynccontextmanager
    async def lifespan(app):
        try:
            yield
        finally:
            if store is not None:
                store.close()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.state.durable_store = store
    app.state.durable_secret = secret
    app.state.settings = settings
    app.state.demo_runner = runner if runner is not None else DemoRunner()
    app.include_router(health_router)
    app.include_router(demo_router)
    app.include_router(durable_router)
    app.include_router(business_router)
    app.include_router(csv_router)
    app.include_router(usage_router)
    install_http_contracts(app)
    return app
