"""ORM models of the events, conversations, actions and handovers tables."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Text, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from src.modules.conversations.domain.conversation_words import (
    ActionOutcome,
    ActionType,
    EventStatus,
    HandoverStatus,
)
from src.shared.infrastructure.persistence.base_models import BaseModel, allowed_words_check


class Event(BaseModel):
    """One incoming customer message and the reply it got."""

    __tablename__ = "events"
    __table_args__ = (
        allowed_words_check("status", EventStatus),
        Index(None, "phone", "seq"),
    )

    # The sender's own id for the message. As primary key it stops a repeat being stored twice.
    event_id: Mapped[str] = mapped_column(Text, primary_key=True)
    phone: Mapped[str] = mapped_column(Text)
    # Position of the message in the customer's conversation, as numbered by the sender.
    seq: Mapped[int] = mapped_column(Integer)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    text: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    # The exact webhook response, kept so that a repeat gets the same answer. Empty until done.
    reply: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Conversation(BaseModel):
    """How far one customer's conversation has got."""

    __tablename__ = "conversations"

    phone: Mapped[str] = mapped_column(Text, primary_key=True)
    # One more than the highest seq handled. A message with a lower seq arrived late.
    next_seq: Mapped[int] = mapped_column(Integer, server_default=text("1"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Action(BaseModel):
    """What one message caused, whether or not it was carried out."""

    __tablename__ = "actions"
    __table_args__ = (
        allowed_words_check("type", ActionType),
        allowed_words_check("outcome", ActionOutcome),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    # Unique, so one message can cause at most one action.
    event_id: Mapped[str] = mapped_column(ForeignKey("events.event_id"), unique=True)
    order_id: Mapped[str | None] = mapped_column(Text)
    type: Mapped[str] = mapped_column(Text)
    # What the action was asked to do, for example the new address.
    arguments: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    outcome: Mapped[str] = mapped_column(Text)
    # Empty when no policy was consulted.
    policy_version: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Handover(BaseModel):
    """A note telling the support team that a human must take over."""

    __tablename__ = "handovers"
    __table_args__ = (allowed_words_check("status", HandoverStatus),)

    id: Mapped[UUID] = mapped_column(primary_key=True, server_default=func.gen_random_uuid())
    event_id: Mapped[str] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(Text)
    order_id: Mapped[str | None] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default=text("'open'"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
