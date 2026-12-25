"""Checks that a session reaches one tenant and no other."""

import pytest
from sqlalchemy import select

from src.modules.orders.infrastructure.orders_models import Order
from src.shared.domain.errors import UnknownTenantError
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_order


async def test_an_order_is_invisible_to_another_tenant(
    open_tenant_session: OpenTenantSession,
) -> None:
    aurora_session = await open_tenant_session("aurora")
    aurora_session.add(build_order())
    await aurora_session.commit()

    for tenant_name, expected_order_ids in (("aurora", ["ORD-2001"]), ("bytekart", [])):
        order_ids = await (await open_tenant_session(tenant_name)).scalars(select(Order.order_id))
        assert order_ids.all() == expected_order_ids


@pytest.mark.parametrize("name", ["public", "pg_catalog", "nobody", "", 'aurora"; DROP TABLE x'])
async def test_a_name_that_is_not_a_tenant_is_refused(
    open_tenant_session: OpenTenantSession, name: str
) -> None:
    with pytest.raises(UnknownTenantError):
        await open_tenant_session(name)
