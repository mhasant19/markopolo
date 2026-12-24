"""Checks what the database guarantees about orders."""

from sqlalchemy import select

from src.modules.orders.infrastructure.orders_models import Order
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_order


def test_two_tenants_can_have_the_same_order_id(open_tenant_session: OpenTenantSession) -> None:
    for tenant_name in ("aurora", "bytekart"):
        session = open_tenant_session(tenant_name)
        session.add(build_order())
        session.commit()

    assert open_tenant_session("aurora").scalars(select(Order.order_id)).all() == ["ORD-2001"]
    assert open_tenant_session("bytekart").scalars(select(Order.order_id)).all() == ["ORD-2001"]
    assert open_tenant_session("greenleaf").scalars(select(Order.order_id)).all() == []
