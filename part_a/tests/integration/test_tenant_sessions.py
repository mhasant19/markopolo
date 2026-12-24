"""Checks that a session reaches one tenant and no other."""

from collections.abc import Callable
from datetime import date

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.modules.orders.infrastructure.orders_models import Order
from src.shared.domain.errors import UnknownTenantError


def test_an_order_is_invisible_to_another_tenant(
    open_tenant_session: Callable[[str], Session],
) -> None:
    aurora_session = open_tenant_session("aurora")
    aurora_session.add(
        Order(
            order_id="ORD-2001",
            phone="+8801711000001",
            item="Jamdani saree",
            item_type="saree",
            qty=1,
            total_bdt=6800,
            order_date=date(2026, 12, 12),
            status="delivered",
            payment="bkash",
        )
    )
    aurora_session.commit()

    assert open_tenant_session("aurora").scalars(select(Order.order_id)).all() == ["ORD-2001"]
    assert open_tenant_session("bytekart").scalars(select(Order.order_id)).all() == []


@pytest.mark.parametrize("name", ["public", "pg_catalog", "nobody", "", 'aurora"; DROP TABLE x'])
def test_a_name_that_is_not_a_tenant_is_refused(
    open_tenant_session: Callable[[str], Session], name: str
) -> None:
    with pytest.raises(UnknownTenantError):
        open_tenant_session(name)
