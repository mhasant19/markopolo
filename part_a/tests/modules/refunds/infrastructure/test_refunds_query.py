"""Checks which refunds each question finds."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.refunds.infrastructure.refunds_query import RefundsQuery
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_order, build_refund

NOW = datetime(2026, 12, 21, 12, tzinfo=UTC)


@pytest.fixture
async def aurora_session(open_tenant_session: OpenTenantSession) -> AsyncSession:
    """A session on one refund per status. The order id is the status, the newest first."""

    session = await open_tenant_session("aurora")
    refunds = [
        ("needs_human", None),
        ("rejected", None),
        ("succeeded", NOW),
        ("sending", NOW),
        ("approved", NOW + timedelta(seconds=1)),
        ("pending_approval", None),
    ]

    for age, (status, next_attempt_at) in enumerate(refunds):
        session.add(build_order(order_id=status))
        await session.flush()
        session.add(
            build_refund(
                order_id=status,
                status=status,
                idempotency_key=status,
                next_attempt_at=next_attempt_at,
                created_at=NOW - timedelta(days=age),
            )
        )

    await session.commit()

    return session


async def test_each_question_finds_its_refunds(aurora_session: AsyncSession) -> None:
    refunds_query = RefundsQuery(aurora_session)

    pending = await refunds_query.find_pending_approval()
    unfinished = await refunds_query.find_unfinished()
    due = await refunds_query.find_due(NOW)

    assert [refund.order_id for refund in pending] == ["pending_approval"]
    assert [refund.order_id for refund in due] == ["sending"]
    # The oldest first.
    assert [refund.order_id for refund in unfinished] == [
        "pending_approval",
        "approved",
        "sending",
        "needs_human",
    ]


async def test_one_refund_is_found_by_its_id_or_its_order(aurora_session: AsyncSession) -> None:
    refunds_query = RefundsQuery(aurora_session)

    refund = await refunds_query.find_by_order("sending")

    assert await refunds_query.find_by_id(refund.id) is refund
    assert await refunds_query.find_by_id(uuid4()) is None
    assert await refunds_query.find_by_order("ORD-9999") is None
