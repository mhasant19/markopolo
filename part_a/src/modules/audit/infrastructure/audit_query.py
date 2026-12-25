"""Reads from the audit table."""

from collections.abc import Sequence

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.audit.infrastructure.audit_models import AuditEntry


class AuditQuery:
    """Finds the entries of one order or one event, oldest first.

    ponytail: neither column has an index, so each call reads the tenant's whole audit table.
    Only an admin looking something up does this. Add indexes when it becomes slow.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_order(self, order_id: str) -> Sequence[AuditEntry]:
        return await self._find(AuditEntry.order_id == order_id)

    async def find_by_event(self, event_id: str) -> Sequence[AuditEntry]:
        return await self._find(AuditEntry.event_id == event_id)

    async def _find(self, condition: ColumnElement[bool]) -> Sequence[AuditEntry]:
        statement = select(AuditEntry).where(condition).order_by(AuditEntry.occurred_at)

        return (await self._session.scalars(statement)).all()
