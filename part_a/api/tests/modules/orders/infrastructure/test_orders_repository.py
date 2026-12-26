"""Checks that an order changes only while it is as the caller saw it."""

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.orders.infrastructure.orders_models import Order
from src.modules.orders.infrastructure.orders_repository import OrdersRepository
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_order

PHONE = "+8801711000001"


@pytest.fixture
async def aurora_session(open_tenant_session: OpenTenantSession) -> AsyncSession:
    """A session on one placed order."""

    session = await open_tenant_session("aurora")
    session.add(build_order(status="placed"))
    await session.commit()

    return session


async def read_order(open_tenant_session: OpenTenantSession) -> Order:
    return await (await open_tenant_session("aurora")).get(Order, "ORD-2001")


async def test_order_is_changed(
    aurora_session: AsyncSession, open_tenant_session: OpenTenantSession
) -> None:
    orders_repository = OrdersRepository(aurora_session)

    assert await orders_repository.change_address("ORD-2001", PHONE, "placed", "House 7")
    assert await orders_repository.mark_cancelled("ORD-2001", PHONE, "placed")
    await aurora_session.commit()

    order = await read_order(open_tenant_session)
    assert (order.address, order.status) == ("House 7", "cancelled")


@pytest.mark.parametrize(
    ("phone", "seen_status"), [(PHONE, "packed"), ("+8801711000002", "placed")]
)
async def test_nothing_changes_for_a_wrong_status_or_phone(
    aurora_session: AsyncSession,
    open_tenant_session: OpenTenantSession,
    phone: str,
    seen_status: str,
) -> None:
    orders_repository = OrdersRepository(aurora_session)

    assert not await orders_repository.mark_cancelled("ORD-2001", phone, seen_status)
    assert not await orders_repository.change_address("ORD-2001", phone, seen_status, "House 7")
    await aurora_session.commit()

    order = await read_order(open_tenant_session)
    assert (order.address, order.status) == (None, "placed")
