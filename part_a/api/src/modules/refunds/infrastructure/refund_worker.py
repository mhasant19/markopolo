"""Pays approved refunds in the background, for as long as the app runs."""

import asyncio

from sqlalchemy.ext.asyncio import AsyncEngine

from src.config.constants import REFUND_WORKER_INTERVAL_SECONDS
from src.modules.audit.application.audit_service import AuditService
from src.modules.refunds.application.payment_provider import PaymentProvider
from src.modules.refunds.application.refund_payments_service import RefundPaymentsService
from src.shared.infrastructure.logging.application_logger import (
    add_to_log_context,
    application_logger,
    start_log_context,
)
from src.shared.infrastructure.persistence.database import list_tenants, open_tenant_session


class RefundWorker:
    """Goes through all tenants every second.

    ponytail: refunds are paid one after the other, so one slow provider call delays the rest.
    Give each tenant its own task when that is too slow.
    """

    def __init__(self, engine: AsyncEngine, payment_provider: PaymentProvider) -> None:
        self._engine = engine
        self._payment_provider = payment_provider

    async def run_forever(self) -> None:
        while True:
            await self.run_pass()
            await asyncio.sleep(REFUND_WORKER_INTERVAL_SECONDS)

    async def run_pass(self) -> None:
        """Send every due refund once. An error is logged, and the next pass tries again."""

        start_log_context()

        try:
            for tenant in await list_tenants(self._engine):
                add_to_log_context(tenant=tenant)
                await self._send_due_refunds(tenant)
        except Exception as error:
            # Nobody waits for this task, so an error that left it would end all payments
            # without a word.
            application_logger.error("The refund worker's pass failed", exc_info=error)

    async def _send_due_refunds(self, tenant: str) -> None:
        async with await open_tenant_session(self._engine, tenant) as session:
            await RefundPaymentsService(
                session=session,
                tenant=tenant,
                audit_service=AuditService(session),
                payment_provider=self._payment_provider,
            ).send_due_refunds()
