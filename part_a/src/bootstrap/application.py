"""Puts the web app together."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from anyio.to_thread import current_default_thread_limiter
from fastapi import FastAPI
from starlette.types import ASGIApp, Receive, Scope, Send

from src.bootstrap import orm_models  # noqa: F401
from src.config.constants import MAX_CONCURRENT_REQUESTS
from src.config.settings import Settings
from src.modules.audit.presentation.audit_router import audit_router
from src.shared.infrastructure.logging.application_logger import (
    application_logger,
    start_log_context,
)
from src.shared.infrastructure.persistence.database import create_database_engine
from src.shared.presentation.exception_handler import register_exception_handlers
from src.shared.presentation.health_router import health_router


def create_application(settings: Settings) -> FastAPI:
    """Build the app from its settings, so that tests can build one with their own."""

    app = FastAPI(
        title="markopolo_fde",
        lifespan=_run_lifespan,
        # The generated documentation pages would be open to everyone.
        openapi_url=None,
    )

    app.state.settings = settings
    app.state.database_engine = create_database_engine(settings.database_url)

    app.add_middleware(LogContextMiddleware)
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(audit_router)

    return app


class LogContextMiddleware:
    """Starts every request with an empty log context, so no line names an earlier tenant."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        start_log_context()
        await self._app(scope, receive, send)


@asynccontextmanager
async def _run_lifespan(app: FastAPI) -> AsyncIterator[None]:
    # All endpoints are synchronous and take a worker thread each. The default of 40 is too few.
    current_default_thread_limiter().total_tokens = MAX_CONCURRENT_REQUESTS
    application_logger.info("The application has started")

    yield

    await app.state.database_engine.dispose()
    application_logger.info("The application has stopped")
