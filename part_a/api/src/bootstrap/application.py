"""Puts the web app together."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress

import httpx
from fastapi import FastAPI
from starlette.types import ASGIApp, Receive, Scope, Send

from src.bootstrap import orm_models  # noqa: F401
from src.bootstrap.intent_reader import create_intent_reader
from src.bootstrap.policy_judges import create_policy_judges
from src.config.settings import Settings
from src.modules.audit.presentation.audit_router import audit_router
from src.modules.conversations.infrastructure.unfinished_messages import (
    answer_unfinished_messages,
)
from src.modules.conversations.presentation.conversations_router import conversations_router
from src.modules.conversations.presentation.webhook_router import webhook_router
from src.modules.dashboard.presentation.dashboard_router import dashboard_router
from src.modules.policies.application.policy_check_service import PolicyCheckService
from src.modules.policies.presentation.policies_router import policies_router
from src.modules.refunds.infrastructure.payment_client import PaymentClient
from src.modules.refunds.infrastructure.refund_worker import RefundWorker
from src.modules.refunds.presentation.refunds_router import refunds_router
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

    # Shared by all model calls, so that connections are reused. It has no limit of its own: a
    # call that waited for a free connection would look like a model that is unavailable.
    app.state.model_http_client = httpx.AsyncClient(
        limits=httpx.Limits(max_connections=None, max_keepalive_connections=20)
    )
    app.state.intent_reader = create_intent_reader(settings, app.state.model_http_client)
    app.state.policy_check_service = PolicyCheckService(
        create_policy_judges(settings, app.state.model_http_client)
    )

    app.state.payment_http_client = httpx.AsyncClient()
    app.state.payment_provider = PaymentClient(
        app.state.payment_http_client, settings.payments_base_url
    )

    app.add_middleware(LogContextMiddleware)
    register_exception_handlers(app)
    app.include_router(health_router)
    app.include_router(webhook_router)
    app.include_router(conversations_router)
    app.include_router(audit_router)
    app.include_router(dashboard_router)
    app.include_router(policies_router)
    app.include_router(refunds_router)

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
    refund_worker = RefundWorker(app.state.database_engine, app.state.payment_provider)
    background_tasks = [
        asyncio.create_task(refund_worker.run_forever()),
        # Not awaited here, so that new messages do not wait for the old ones.
        asyncio.create_task(
            answer_unfinished_messages(
                app.state.database_engine,
                app.state.intent_reader,
                app.state.policy_check_service,
            )
        ),
    ]
    application_logger.info("The application has started")

    yield

    # A refund caught in the middle stays `sending`, and a message stays `received`. Both are
    # finished after the next start.
    for background_task in background_tasks:
        background_task.cancel()

        with suppress(asyncio.CancelledError):
            await background_task

    await app.state.payment_http_client.aclose()
    await app.state.model_http_client.aclose()
    await app.state.database_engine.dispose()
    application_logger.info("The application has stopped")
