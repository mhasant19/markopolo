"""Reads from the events, conversations, actions and handovers tables."""

from collections.abc import Sequence
from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import Integer, Row, cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.conversations.domain.conversation_rules import STATE_CHANGING_ACTIONS
from src.modules.conversations.domain.conversation_words import (
    FAILED_MESSAGE_REASON_PREFIX,
    EventStatus,
    HandoverStatus,
)
from src.modules.conversations.infrastructure.conversations_models import (
    Action,
    Conversation,
    Event,
    Handover,
)


class ConversationsQuery:
    """Finds the messages of the session's tenant and what came of them."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_event_for_update(self, event_id: str) -> Event | None:
        """Return the event as it is now, and keep others from changing it until the commit."""

        statement = (
            select(Event)
            .where(Event.event_id == event_id)
            .with_for_update()
            # The session may have read it before another transaction finished it.
            .execution_options(populate_existing=True)
        )

        return await self._session.scalar(statement)

    async def find_next_seq(self, phone: str) -> int:
        """Return one more than the highest seq handled. It is 1 for a new customer."""

        next_seq = await self._session.scalar(
            select(Conversation.next_seq).where(Conversation.phone == phone)
        )

        return next_seq or 1

    async def find_recent_texts(self, phone: str, limit: int) -> list[str]:
        """Return the customer's last few answered messages, the oldest first."""

        statement = (
            select(Event.text)
            .where(Event.phone == phone, Event.status == EventStatus.DONE)
            .order_by(Event.seq.desc(), Event.received_at.desc())
            .limit(limit)
        )

        return list((await self._session.scalars(statement)).all())[::-1]

    async def find_newest_change(self, phone: str) -> Action | None:
        """Return the last thing the customer asked to have done. A question does not count."""

        statement = (
            select(Action)
            .join(Event, Event.event_id == Action.event_id)
            .where(Event.phone == phone, Action.type.in_(STATE_CHANGING_ACTIONS))
            .order_by(Action.created_at.desc())
            .limit(1)
        )

        return await self._session.scalar(statement)

    async def find_unfinished_events(self) -> Sequence[Event]:
        """Return every message that has no reply yet, the oldest first."""

        statement = (
            select(Event)
            .where(Event.status == EventStatus.RECEIVED)
            .order_by(Event.received_at, Event.seq)
        )

        return (await self._session.scalars(statement)).all()

    async def find_handover(self, handover_id: UUID) -> Handover | None:
        return await self._session.scalar(select(Handover).where(Handover.id == handover_id))

    async def find_open_handovers(self) -> Sequence[Handover]:
        """Return everything a person still has to look at, the oldest first."""

        statement = (
            select(Handover)
            .where(Handover.status == HandoverStatus.OPEN)
            .order_by(Handover.created_at)
        )

        return (await self._session.scalars(statement)).all()

    async def summarise_messages(self, since: datetime) -> Row[Any]:
        """Return how many messages arrived from `since` until now, and how long they waited.

        The wait runs from the arrival of a message to its reply, so it is what the customer
        saw. A message without a reply yet has no wait.
        """

        wait_ms = func.extract("epoch", Event.finished_at - Event.received_at) * 1000
        statement = select(
            func.count().label("message_count"),
            func.count()
            .filter(Event.reply["degraded"].as_boolean())
            .label("degraded_message_count"),
            cast(func.avg(wait_ms), Integer).label("average_wait_ms"),
            cast(func.percentile_cont(0.95).within_group(wait_ms), Integer).label("p95_wait_ms"),
        ).where(Event.received_at >= since)

        return (await self._session.execute(statement)).one()

    async def count_failed_messages(self, since: datetime) -> int:
        """Return how many messages an error stopped from `since` until now."""

        statement = (
            select(func.count())
            .select_from(Handover)
            .where(
                Handover.created_at >= since,
                Handover.reason.startswith(FAILED_MESSAGE_REASON_PREFIX),
            )
        )

        return await self._session.scalar(statement) or 0

    async def count_stuck_messages(self, received_before: datetime) -> int:
        """Return how many messages that arrived before the given time still have no reply."""

        statement = (
            select(func.count())
            .select_from(Event)
            .where(Event.status == EventStatus.RECEIVED, Event.received_at < received_before)
        )

        return await self._session.scalar(statement) or 0
