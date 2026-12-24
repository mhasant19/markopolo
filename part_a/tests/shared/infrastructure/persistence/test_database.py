"""Checks that a session reaches one tenant and no other."""

import pytest
from sqlalchemy import select

from src.modules.orders.infrastructure.orders_models import Order
from src.shared.domain.errors import UnknownTenantError
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_order


def test_an_order_is_invisible_to_another_tenant(open_tenant_session: OpenTenantSession) -> None:
    aurora_session = open_tenant_session("aurora")
    aurora_session.add(build_order())
    aurora_session.commit()

    assert open_tenant_session("aurora").scalars(select(Order.order_id)).all() == ["ORD-2001"]
    assert open_tenant_session("bytekart").scalars(select(Order.order_id)).all() == []


@pytest.mark.parametrize("name", ["public", "pg_catalog", "nobody", "", 'aurora"; DROP TABLE x'])
def test_a_name_that_is_not_a_tenant_is_refused(
    open_tenant_session: OpenTenantSession, name: str
) -> None:
    with pytest.raises(UnknownTenantError):
        open_tenant_session(name)
