"""ORM model of the refunds table."""

from datetime import datetime
from uuid import UUID

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column

from src.modules.refunds.domain.refund_words import RefundReason, RefundStatus
from src.shared.infrastructure.persistence.base_models import BaseModel, allowed_words_check


class Refund(BaseModel):
    """The one refund an order can have, from the request to the money being sent."""

    __tablename__ = "refunds"
    __table_args__ = (
        CheckConstraint("amount_bdt > 0", name="amount_bdt"),
        allowed_words_check("reason", RefundReason),
        allowed_words_check("status", RefundStatus),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    # Unique, so the database itself refuses a second refund for an order.
    order_id: Mapped[str] = mapped_column(ForeignKey("orders.order_id"), unique=True)
    amount_bdt: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    # Sent with every payment attempt, so the provider can recognise a repeat.
    idempotency_key: Mapped[str] = mapped_column(Text, unique=True)
    # The customer message that asked for the refund.
    event_id: Mapped[str] = mapped_column(Text)
    policy_version: Mapped[int] = mapped_column(Integer)
    # The person or the rule that approved or rejected.
    approver: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Payment attempts made so far.
    attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    # The refund worker leaves the refund alone until this time.
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The payment provider's own id for the refund.
    provider_refund_id: Mapped[str | None] = mapped_column(Text)
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
