"""Reads from the audit table."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import ColumnElement, Integer, Row, cast, func, select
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

    async def summarise_model_use(self, since: datetime) -> Row[Any]:
        """Return what the models cost and how long they took, from `since` until now.

        A step is one audit entry for which a model was asked: reading a message, or checking
        the policy. Only such entries have a latency. A step that used several model calls
        counts once, with their costs and times added up.
        """

        statement = select(
            func.count().label("step_count"),
            func.count(AuditEntry.event_id.distinct()).label("message_count"),
            func.coalesce(func.sum(AuditEntry.cost_usd), 0).label("total_cost_usd"),
            # count() skips empty values, so the difference is the steps without a cost.
            (func.count() - func.count(AuditEntry.cost_usd)).label("step_without_cost_count"),
            cast(func.avg(AuditEntry.latency_ms), Integer).label("average_latency_ms"),
            cast(func.percentile_cont(0.95).within_group(AuditEntry.latency_ms), Integer).label(
                "p95_latency_ms"
            ),
        ).where(AuditEntry.occurred_at >= since, AuditEntry.latency_ms.is_not(None))

        return (await self._session.execute(statement)).one()

    async def _find(self, condition: ColumnElement[bool]) -> Sequence[AuditEntry]:
        statement = select(AuditEntry).where(condition).order_by(AuditEntry.occurred_at)

        return (await self._session.scalars(statement)).all()
