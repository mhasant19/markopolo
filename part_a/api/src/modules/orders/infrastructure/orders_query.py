"""Reads from the orders table."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.orders.infrastructure.orders_models import Order


class OrdersQuery:
    """Finds a customer's own orders.

    Every method needs the customer's phone. There is deliberately no way to find an order by
    its id alone, so no caller can forget to check whose it is.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_by_phone(self, phone: str) -> Sequence[Order]:
        """Return all orders of the customer, the newest first and undated ones last."""

        statement = (
            select(Order)
            .where(Order.phone == phone)
            .order_by(Order.order_date.desc().nulls_last(), Order.order_id)
        )

        return (await self._session.scalars(statement)).all()

    async def find_one(self, order_id: str, phone: str) -> Order | None:
        """Return the order, or None when it does not exist or is another customer's."""

        statement = (
            select(Order)
            .where(Order.order_id == order_id, Order.phone == phone)
            # The session may have read this order earlier. What counts is how it is now.
            .execution_options(populate_existing=True)
        )

        return (await self._session.scalars(statement)).one_or_none()
