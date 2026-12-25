"""Writes to the audit table."""

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.audit.infrastructure.audit_models import AuditEntry


class AuditRepository:
    """Adds entries. There is no update and no delete, and the database refuses both."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def insert(self, entry: AuditEntry) -> None:
        # The column's default is the time the transaction began. That would give every entry
        # of one message the same time, and their order would be lost.
        entry.occurred_at = func.clock_timestamp()

        self._session.add(entry)
        await self._session.flush()
