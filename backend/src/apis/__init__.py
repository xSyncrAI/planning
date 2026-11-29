"""FastAPI application factory."""

from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI

from src.access_policy import install_policy
from src.apis.accounts import AccountRuntime
from src.apis.accounts import router as account_router
from src.apis.analysis import router as analysis_router
from src.apis.case_corrections import router as correction_router
from src.apis.case_decisions import router as decision_router
from src.apis.case_history import router as history_router
from src.apis.cases import router as case_router
from src.apis.demo import router as demo_router
from src.apis.evaluation import router as evaluation_router
from src.apis.evidence_content import router as content_router
from src.apis.health import router as health_router
from src.apis.intake import router as intake_router
from src.apis.intake_collections import router as collection_router
from src.apis.intake_provenance import router as provenance_router
from src.apis.link_discovery import router as link_router
from src.apis.summary import router as summary_router
from src.apis.upload_requests import router as upload_request_router
from src.apis.usage import router as usage_router
from src.authorization import BusinessRuntime
from src.config import Settings
from src.evidence_content import ContentRuntime
from src.http_contracts import install_http_contracts


def create_app(
    settings: Settings | None = None,
    *,
    workflow_transport: httpx.AsyncBaseTransport | None = None,
) -> FastAPI:
    settings = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        async with httpx.AsyncClient(
            base_url=settings.workflow_base_url,
            timeout=settings.workflow_timeout_seconds,
            follow_redirects=False,
            trust_env=False,
            transport=workflow_transport,
        ) as client:
            app.state.workflow_client = client
            validator = None
            normalizer = None
            if settings.validation_enabled:
                from src.evidence_validation import Validator

                validator = Validator(app.state.business, settings)
                app.state.validator = validator
                await validator.start()
            if settings.normalization_enabled:
                from src.evidence_normalization import Normalizer

                normalizer = Normalizer(app.state.business, settings)
                app.state.normalizer = normalizer
                await normalizer.start()
            try:
                yield
            finally:
                if normalizer is not None:
                    await normalizer.close()
                if validator is not None:
                    await validator.close()
                app.state.accounts.close()
                app.state.business.close()
                app.state.content.close()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        debug=settings.debug,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.accounts = AccountRuntime(settings)
    app.state.business = BusinessRuntime(settings)
    app.state.content = ContentRuntime(settings)
    app.include_router(account_router)
    app.include_router(analysis_router)
    app.include_router(intake_router)
    app.include_router(collection_router)
    app.include_router(content_router)
    app.include_router(provenance_router)
    app.include_router(case_router)
    app.include_router(summary_router)
    app.include_router(evaluation_router)
    app.include_router(correction_router)
    app.include_router(decision_router)
    app.include_router(history_router)
    app.include_router(link_router)
    app.include_router(upload_request_router)
    app.include_router(usage_router)
    app.include_router(health_router)
    app.include_router(demo_router)
    install_policy(app)
    install_http_contracts(app)
    return app
