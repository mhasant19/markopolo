"""ORM model of the orders table."""

from datetime import date, datetime

from sqlalchemy import Date, DateTime, Integer, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from src.modules.orders.domain.order_words import ItemType, OrderStatus, PaymentMethod
from src.shared.infrastructure.persistence.base_models import BaseModel, allowed_words_check


class Order(BaseModel):
    """One customer order. The schema it sits in says which tenant it belongs to."""

    __tablename__ = "orders"
    __table_args__ = (
        allowed_words_check("item_type", ItemType),
        allowed_words_check("status", OrderStatus),
        allowed_words_check("payment", PaymentMethod),
    )

    # Unique inside one tenant only. Two tenants can both have an ORD-2001.
    order_id: Mapped[str] = mapped_column(Text, primary_key=True)
    # Always +8801XXXXXXXXX. This is what ties an order to a customer.
    phone: Mapped[str] = mapped_column(Text, index=True)
    item: Mapped[str] = mapped_column(Text)
    item_type: Mapped[str] = mapped_column(Text)
    qty: Mapped[int] = mapped_column(Integer)
    # Whole BDT. Can be negative in a row the client exported wrongly.
    total_bdt: Mapped[int] = mapped_column(Integer)
    # Empty when the export held no real date.
    order_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text)
    payment: Mapped[str] = mapped_column(Text)
    # Empty until the customer changes it. The export has no addresses.
    address: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
