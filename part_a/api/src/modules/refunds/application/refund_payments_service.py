"""Pays approved refunds through the payment provider, each exactly once."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from src.config.constants import REFUND_MAX_ATTEMPTS
from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.domain.audit_words import ActorType
from src.modules.refunds.application.payment_provider import (
    PaymentProvider,
    PaymentResult,
    PaymentStatus,
)
from src.modules.refunds.domain.refund_rules import compute_wait_seconds, find_statuses_before
from src.modules.refunds.domain.refund_words import RefundStatus
from src.modules.refunds.infrastructure.refunds_models import Refund
from src.modules.refunds.infrastructure.refunds_query import RefundsQuery
from src.modules.refunds.infrastructure.refunds_repository import RefundsRepository
from src.shared.infrastructure.logging.application_logger import application_logger


class RefundPaymentsService:
    """Makes payment attempts, and commits after each step that writes.

    So a crash at any point leaves a true record. There is no separate recovery: a refund left
    in `approved` or `sending` is simply due again once its next attempt time has passed.
    """

    def __init__(
        self,
        *,
        session: AsyncSession,
        tenant: str,
        audit_service: AuditService,
        payment_provider: PaymentProvider,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._audit_service = audit_service
        self._payment_provider = payment_provider
        self._refunds_query = RefundsQuery(session)
        self._refunds_repository = RefundsRepository(session)

    async def send_due_refunds(self) -> int:
        """Make one payment attempt for every refund that is due, and return how many."""

        due_refunds = await self._refunds_query.find_due(datetime.now(UTC))

        for refund in due_refunds:
            await self._attempt_payment(refund)

        return len(due_refunds)

    async def _attempt_payment(self, refund: Refund) -> None:
        is_last_look = refund.attempts >= REFUND_MAX_ATTEMPTS

        if not is_last_look and not await self._claim(refund):
            return

        # An earlier attempt may have moved the money without us hearing about it, because it
        # timed out or because we crashed. So the provider is always asked first.
        result = await self._payment_provider.find_refund(self._tenant, refund.order_id)

        if result.status == PaymentStatus.NOT_PAID and not is_last_look:
            result = await self._payment_provider.send_refund(
                tenant=self._tenant,
                order_id=refund.order_id,
                amount_bdt=refund.amount_bdt,
                idempotency_key=refund.idempotency_key,
            )

        await self._store_result(refund, result, is_last_look)

    async def _claim(self, refund: Refund) -> bool:
        """Say `sending` in the database before any money is asked for."""

        now = datetime.now(UTC)
        wait = timedelta(seconds=compute_wait_seconds(refund.attempts + 1))
        was_claimed = await self._refunds_repository.claim_for_sending(
            refund.id, find_statuses_before(RefundStatus.SENDING), now, now + wait
        )
        await self._session.commit()

        return was_claimed

    async def _store_result(
        self, refund: Refund, result: PaymentResult, is_last_look: bool
    ) -> None:
        if result.status == PaymentStatus.PAID:
            new_status, error = RefundStatus.SUCCEEDED, None
        elif is_last_look:
            new_status = RefundStatus.NEEDS_HUMAN
            error = f"Attempt limit reached. {refund.last_error or result.error}"
        elif result.status == PaymentStatus.REJECTED:
            new_status, error = RefundStatus.NEEDS_HUMAN, result.error
        else:
            # Tried again when the next attempt time passes.
            new_status, error = RefundStatus.SENDING, result.error

        was_moved = await self._refunds_repository.move(
            refund.id,
            find_statuses_before(new_status),
            new_status,
            provider_refund_id=result.refund_id,
            last_error=error,
        )

        application_logger.info(
            "Refund payment attempted",
            order_id=refund.order_id,
            result=result.status,
            refund_status=new_status,
            reason=error,
        )

        if was_moved and new_status != RefundStatus.SENDING:
            await self._audit_service.record_decision(
                actor_type=ActorType.SYSTEM,
                actor_name="refund worker",
                decision=f"refund_{new_status}",
                inputs={
                    "refund_id": str(refund.id),
                    "amount_bdt": refund.amount_bdt,
                    "provider_refund_id": result.refund_id,
                    "error": error,
                },
                event_id=refund.event_id,
                order_id=refund.order_id,
                policy_version=refund.policy_version,
            )

        await self._session.commit()
