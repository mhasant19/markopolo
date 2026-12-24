"""ORM model of the audit table."""

from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, Integer, Numeric, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.modules.audit.domain.audit_words import ActorType
from src.shared.infrastructure.persistence.base_models import BaseModel, allowed_words_check


class AuditEntry(BaseModel):
    """One recorded decision.

    Rows are never changed or deleted, and a database trigger enforces it. There are no
    foreign keys, so an entry can be written whatever state the other tables are in.
    """

    __tablename__ = "audit"
    __table_args__ = (allowed_words_check("actor_type", ActorType),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    event_id: Mapped[str | None] = mapped_column(Text)
    order_id: Mapped[str | None] = mapped_column(Text)
    actor_type: Mapped[str] = mapped_column(Text)
    # The model name with its prompt version, the rule name, or the person's name.
    actor_name: Mapped[str] = mapped_column(Text)
    # What the actor saw when deciding: the message, order ids, intent.
    inputs: Mapped[dict[str, Any]] = mapped_column(JSONB)
    policy_version: Mapped[int | None] = mapped_column(Integer)
    decision: Mapped[str] = mapped_column(Text)
    # US dollars, set only when a model was called. A call costs a fraction of a cent.
    cost_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 6))
    latency_ms: Mapped[int | None] = mapped_column(Integer)
