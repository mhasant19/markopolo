"""Writes to the refunds table.

Each change is one statement that names what the refund must look like for it to apply. So
when two workers or two approvers act at once, the database lets only one of them through.
"""

from collections.abc import Iterable
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.refunds.domain.refund_words import RefundStatus
from src.modules.refunds.infrastructure.refunds_models import Refund


class RefundsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def insert_unless_exists(self, **values: Any) -> bool:
        """Create a refund. Return False when the order already has one."""

        # A row comes back only when one was created. The row count is not set for an insert.
        statement = insert(Refund).values(**values).on_conflict_do_nothing().returning(Refund.id)

        return await self._session.scalar(statement) is not None

    async def move(
        self,
        refund_id: UUID,
        from_statuses: Iterable[RefundStatus],
        to_status: RefundStatus,
        **values: Any,
    ) -> bool:
        """Change the status. Return False when the refund was in none of the named ones."""

        statement = (
            update(Refund)
            .where(Refund.id == refund_id, Refund.status.in_(from_statuses))
            .values(status=to_status, **values)
        )

        return (await self._session.execute(statement)).rowcount == 1

    async def claim_for_sending(
        self,
        refund_id: UUID,
        from_statuses: Iterable[RefundStatus],
        now: datetime,
        next_attempt_at: datetime,
    ) -> bool:
        """Take the refund for one payment attempt. Return False when it is not to be had.

        The next attempt time moves into the future at once, so a second worker that tries
        the same refund at the same moment no longer finds it due.
        """

        statement = (
            update(Refund)
            .where(
                Refund.id == refund_id,
                Refund.status.in_(from_statuses),
                Refund.next_attempt_at <= now,
            )
            .values(
                status=RefundStatus.SENDING,
                attempts=Refund.attempts + 1,
                next_attempt_at=next_attempt_at,
            )
            .execution_options(synchronize_session=False)
        )

        return (await self._session.execute(statement)).rowcount == 1
