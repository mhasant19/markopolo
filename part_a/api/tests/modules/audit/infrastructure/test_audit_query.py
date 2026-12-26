"""Checks which audit entries are found, and in which order."""

from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.audit.infrastructure.audit_query import AuditQuery
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_audit_entry


@pytest.fixture
async def aurora_session(open_tenant_session: OpenTenantSession) -> AsyncSession:
    """A session on three stored entries, the newest inserted first."""

    session = await open_tenant_session("aurora")
    session.add_all(
        [
            build_audit_entry(
                decision="newer",
                order_id="ORD-2001",
                event_id="e02",
                occurred_at=datetime(2026, 12, 21, tzinfo=UTC),
            ),
            build_audit_entry(
                decision="older",
                order_id="ORD-2001",
                event_id="e01",
                occurred_at=datetime(2026, 12, 20, tzinfo=UTC),
            ),
            build_audit_entry(
                decision="other order",
                order_id="ORD-2002",
                event_id="e01",
                occurred_at=datetime(2026, 12, 22, tzinfo=UTC),
            ),
        ]
    )
    await session.commit()

    return session


async def test_find_by_order_returns_oldest_first(aurora_session: AsyncSession) -> None:
    entries = await AuditQuery(aurora_session).find_by_order("ORD-2001")

    assert [entry.decision for entry in entries] == ["older", "newer"]


async def test_find_by_event_returns_oldest_first(aurora_session: AsyncSession) -> None:
    entries = await AuditQuery(aurora_session).find_by_event("e01")

    assert [entry.decision for entry in entries] == ["older", "other order"]


@pytest.mark.usefixtures("aurora_session")
async def test_another_tenant_finds_nothing(open_tenant_session: OpenTenantSession) -> None:
    bytekart_session = await open_tenant_session("bytekart")

    assert await AuditQuery(bytekart_session).find_by_order("ORD-2001") == []
