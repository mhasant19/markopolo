"""Checks which audit entries are found, and in which order."""

from datetime import UTC, datetime
from decimal import Decimal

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


async def test_model_use_counts_only_the_steps_of_the_period(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    since = datetime(2026, 12, 21, tzinfo=UTC)
    in_period = datetime(2026, 12, 21, 6, tzinfo=UTC)
    session.add_all(
        [
            build_audit_entry(
                event_id="e01", cost_usd=Decimal("0.0002"), latency_ms=1000, occurred_at=in_period
            ),
            build_audit_entry(
                event_id="e01", cost_usd=Decimal("0.0001"), latency_ms=3000, occurred_at=in_period
            ),
            # The provider reported no cost.
            build_audit_entry(event_id="e02", latency_ms=8000, occurred_at=in_period),
            # No model was asked.
            build_audit_entry(event_id="e03", occurred_at=in_period),
            # Before the period.
            build_audit_entry(
                event_id="e04",
                cost_usd=Decimal("0.5"),
                latency_ms=9000,
                occurred_at=datetime(2026, 12, 20, tzinfo=UTC),
            ),
        ]
    )
    await session.flush()

    model_use = await AuditQuery(session).summarise_model_use(since)

    assert model_use._asdict() == {
        "step_count": 3,
        "message_count": 2,
        "total_cost_usd": Decimal("0.0003"),
        "step_without_cost_count": 1,
        "average_latency_ms": 4000,
        # Between the two slowest steps, 3000 and 8000.
        "p95_latency_ms": 7500,
    }


async def test_model_use_of_a_period_without_model_steps(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")

    model_use = await AuditQuery(session).summarise_model_use(datetime(2026, 12, 21, tzinfo=UTC))

    assert (model_use.step_count, model_use.total_cost_usd) == (0, 0)
    assert (model_use.average_latency_ms, model_use.p95_latency_ms) == (None, None)
