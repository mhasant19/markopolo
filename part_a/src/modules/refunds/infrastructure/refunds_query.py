"""Reads from the refunds table."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.refunds.domain.refund_words import RefundStatus
from src.modules.refunds.infrastructure.refunds_models import Refund


class RefundsQuery:
    """Finds refunds of the session's tenant, always as they are in the database now."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_id(self, refund_id: UUID) -> Refund | None:
        return next(iter(await self._find(Refund.id == refund_id)), None)

    async def find_by_order(self, order_id: str) -> Refund | None:
        return next(iter(await self._find(Refund.order_id == order_id)), None)

    async def find_pending_approval(self) -> Sequence[Refund]:
        """Return the refunds a person has to decide about, the longest waiting first."""

        return await self._find(Refund.status == RefundStatus.PENDING_APPROVAL)

    async def find_unfinished(self) -> Sequence[Refund]:
        """Return every refund somebody or something still has to act on, the oldest first."""

        finished = (RefundStatus.SUCCEEDED, RefundStatus.REJECTED)

        return await self._find(Refund.status.not_in(finished))

    async def find_due(self, now: datetime) -> Sequence[Refund]:
        """Return the refunds whose next payment attempt should be made now."""

        payable = (RefundStatus.APPROVED, RefundStatus.SENDING)

        return await self._find(Refund.status.in_(payable) & (Refund.next_attempt_at <= now))

    async def _find(self, condition: ColumnElement[bool]) -> Sequence[Refund]:
        statement = (
            select(Refund)
            .where(condition)
            .order_by(Refund.created_at, Refund.order_id)
            # The session may have read a refund before another transaction changed it.
            .execution_options(populate_existing=True)
        )

        return (await self._session.scalars(statement)).all()
