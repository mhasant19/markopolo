"""Checks what the database guarantees about orders."""

from sqlalchemy import select

from src.modules.orders.infrastructure.orders_models import Order
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_order


async def test_two_tenants_can_have_the_same_order_id(
    open_tenant_session: OpenTenantSession,
) -> None:
    for tenant_name in ("aurora", "bytekart"):
        session = await open_tenant_session(tenant_name)
        session.add(build_order())
        await session.commit()

    for tenant_name, expected_order_ids in (
        ("aurora", ["ORD-2001"]),
        ("bytekart", ["ORD-2001"]),
        ("greenleaf", []),
    ):
        order_ids = await (await open_tenant_session(tenant_name)).scalars(select(Order.order_id))
        assert order_ids.all() == expected_order_ids
