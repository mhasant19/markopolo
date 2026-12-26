"""Checks that a refund is created once, and changes only from the state the caller names."""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select

from src.modules.refunds.domain.refund_words import RefundStatus
from src.modules.refunds.infrastructure.refunds_models import Refund
from src.modules.refunds.infrastructure.refunds_repository import RefundsRepository
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_order, build_refund

NOW = datetime(2026, 12, 21, 12, tzinfo=UTC)
PAYABLE = [RefundStatus.APPROVED, RefundStatus.SENDING]


async def store_refund(open_tenant_session: OpenTenantSession, **values: Any) -> Refund:
    session = await open_tenant_session("aurora")
    session.add(build_order())
    await session.flush()
    refund = build_refund(**values)
    session.add(refund)
    await session.commit()

    return refund


async def read_refunds(open_tenant_session: OpenTenantSession) -> list[Refund]:
    return list(await (await open_tenant_session("aurora")).scalars(select(Refund)))


async def test_second_refund_for_an_order_is_not_created(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    session.add(build_order())
    await session.commit()
    refunds_repository = RefundsRepository(session)
    values = {
        "order_id": "ORD-2001",
        "amount_bdt": 6800,
        "reason": "damaged",
        "status": "pending_approval",
        "idempotency_key": "refund:aurora:ORD-2001",
        "event_id": "e01",
        "policy_version": 2,
    }

    assert await refunds_repository.insert_unless_exists(**values)
    assert not await refunds_repository.insert_unless_exists(**values)
    await session.commit()

    assert len(await read_refunds(open_tenant_session)) == 1


async def test_move_needs_the_right_current_status(
    open_tenant_session: OpenTenantSession,
) -> None:
    refund = await store_refund(open_tenant_session)
    session = await open_tenant_session("aurora")
    refunds_repository = RefundsRepository(session)

    assert not await refunds_repository.move(refund.id, PAYABLE, RefundStatus.SUCCEEDED)
    assert await refunds_repository.move(
        refund.id, [RefundStatus.PENDING_APPROVAL], RefundStatus.APPROVED, approver="Rahim"
    )
    await session.commit()

    [stored] = await read_refunds(open_tenant_session)
    assert (stored.status, stored.approver) == ("approved", "Rahim")


async def test_two_workers_cannot_claim_the_same_refund(
    open_tenant_session: OpenTenantSession,
) -> None:
    refund = await store_refund(open_tenant_session, status="approved", next_attempt_at=NOW)

    async def claim() -> bool:
        session = await open_tenant_session("aurora")
        was_claimed = await RefundsRepository(session).claim_for_sending(
            refund.id, PAYABLE, NOW, NOW + timedelta(seconds=1)
        )
        # Long enough for the other to arrive at the same row.
        await asyncio.sleep(0.05)
        await session.commit()

        return was_claimed

    assert sorted(await asyncio.gather(claim(), claim())) == [False, True]

    [stored] = await read_refunds(open_tenant_session)
    assert (stored.status, stored.attempts) == ("sending", 1)


@pytest.mark.parametrize(
    "values",
    [
        {"status": "approved", "next_attempt_at": NOW + timedelta(seconds=1)},
        {"status": "pending_approval", "next_attempt_at": NOW},
        {"status": "succeeded", "next_attempt_at": NOW},
    ],
    ids=["not due yet", "not approved", "already paid"],
)
async def test_refund_that_must_not_be_paid_now_is_not_claimed(
    open_tenant_session: OpenTenantSession, values: dict
) -> None:
    refund = await store_refund(open_tenant_session, **values)
    session = await open_tenant_session("aurora")

    assert not await RefundsRepository(session).claim_for_sending(
        refund.id, PAYABLE, NOW, NOW + timedelta(seconds=9)
    )
