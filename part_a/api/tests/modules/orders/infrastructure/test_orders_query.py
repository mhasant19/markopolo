"""Checks that a customer's own orders are found, and nobody else's."""

from datetime import date

from src.modules.orders.infrastructure.orders_query import OrdersQuery
from tests.conftest import OpenTenantSession
from tests.fixtures.order_fixtures import ORDERS
from tests.fixtures.row_builders import build_order


async def test_order_of_another_customer_looks_like_no_order(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    session.add(build_order(**ORDERS["aurora_saree"].values))
    await session.commit()
    orders_query = OrdersQuery(session)

    assert (await orders_query.find_one("ORD-2001", "+8801711000001")).item == "Jamdani saree"
    assert await orders_query.find_one("ORD-2001", "+8801711000002") is None
    assert await orders_query.find_one("ORD-9999", "+8801711000002") is None


async def test_orders_of_a_customer_are_newest_first(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    session.add_all(
        [
            build_order(order_id="undated", order_date=None),
            build_order(order_id="older", order_date=date(2026, 12, 1)),
            build_order(order_id="newer", order_date=date(2026, 12, 2)),
            build_order(order_id="other customer", phone="+8801711000002"),
        ]
    )
    await session.commit()

    orders = await OrdersQuery(session).find_by_phone("+8801711000001")

    assert [order.order_id for order in orders] == ["newer", "older", "undated"]
