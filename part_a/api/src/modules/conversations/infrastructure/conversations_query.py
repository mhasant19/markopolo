"""Reads from the events, conversations, actions and handovers tables."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.conversations.domain.conversation_rules import STATE_CHANGING_ACTIONS
from src.modules.conversations.domain.conversation_words import EventStatus, HandoverStatus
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
