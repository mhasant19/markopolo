"""Writes to the orders table."""

from typing import Any

from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.orders.domain.order_words import OrderStatus
from src.modules.orders.infrastructure.orders_models import Order


class OrdersRepository:
    """Adds orders, and changes one only when it is still as the caller last saw it.

    Each change returns whether a row changed. False means that the order changed in between.
    """

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def insert_missing(self, orders: list[dict[str, Any]]) -> int:
        """Add the orders whose id is not stored yet, and return how many those are."""

        statement = insert(Order).values(orders).on_conflict_do_nothing().returning(Order.order_id)

        return len((await self._session.scalars(statement)).all())

    async def mark_cancelled(self, order_id: str, phone: str, seen_status: str) -> bool:
        return await self._update(order_id, phone, seen_status, status=OrderStatus.CANCELLED)

    async def change_address(
        self, order_id: str, phone: str, seen_status: str, new_address: str
    ) -> bool:
        return await self._update(order_id, phone, seen_status, address=new_address)

    async def _update(self, order_id: str, phone: str, seen_status: str, **new_values: Any) -> bool:
        statement = (
            update(Order)
            .where(Order.order_id == order_id, Order.phone == phone, Order.status == seen_status)
            .values(**new_values)
        )

        return (await self._session.execute(statement)).rowcount == 1
