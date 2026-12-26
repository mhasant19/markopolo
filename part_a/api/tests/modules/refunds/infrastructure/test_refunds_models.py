"""Checks what the database guarantees about refunds."""

import pytest
from sqlalchemy.exc import IntegrityError

from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_order, build_refund


async def test_order_cannot_have_a_second_refund(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    session.add(build_order())
    await session.flush()
    session.add(build_refund(idempotency_key="first"))
    await session.commit()

    # A different key, so that only the order id can be what stops it.
    session.add(build_refund(idempotency_key="second"))

    with pytest.raises(IntegrityError, match="uq_refunds_order_id"):
        await session.commit()
