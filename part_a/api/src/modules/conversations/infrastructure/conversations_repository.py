"""Writes to the events, conversations, actions and handovers tables."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.conversations.domain.conversation_words import EventStatus, HandoverStatus
from src.modules.conversations.infrastructure.conversations_models import (
    Action,
    Conversation,
    Event,
    Handover,
)


class ConversationsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def insert_event_unless_exists(self, **values: Any) -> bool:
        """Store a message. Return False when an event with this id is already stored."""

        statement = (
            insert(Event)
            .values(status=EventStatus.RECEIVED, **values)
            .on_conflict_do_nothing()
            .returning(Event.event_id)
        )

        return await self._session.scalar(statement) is not None

    async def lock_customer(self, tenant: str, phone: str) -> None:
        """Wait until no other transaction handles this customer, then keep the others out.

        PostgreSQL lets go of the lock when the transaction ends, also when the app dies.
        Two customers whose keys have the same hash wait for each other, which does no harm.
        """

        key = func.hashtextextended(f"{tenant}:{phone}", 0)

        await self._session.execute(select(func.pg_advisory_xact_lock(key)))

    async def finish_event(self, event_id: str, reply: dict[str, Any], now: datetime) -> None:
        await self._session.execute(
            update(Event)
            .where(Event.event_id == event_id)
            .values(status=EventStatus.DONE, reply=reply, finished_at=now)
        )

    async def set_next_seq(self, phone: str, next_seq: int) -> None:
        """Store the next expected seq, also for a customer who never wrote before."""

        statement = insert(Conversation).values(phone=phone, next_seq=next_seq)

        await self._session.execute(
            statement.on_conflict_do_update(
                index_elements=[Conversation.phone],
                set_={"next_seq": next_seq, "updated_at": func.now()},
            )
        )

    async def insert_action(self, **values: Any) -> None:
        await self._session.execute(insert(Action).values(**values))

    async def insert_handover(self, **values: Any) -> None:
        await self._session.execute(insert(Handover).values(**values))

    async def close_handover(self, handover_id: UUID, now: datetime) -> bool:
        """Mark the handover as dealt with. Return False when it was not open."""

        statement = (
            update(Handover)
            .where(Handover.id == handover_id, Handover.status == HandoverStatus.OPEN)
            .values(status=HandoverStatus.CLOSED, closed_at=now)
        )

        return (await self._session.execute(statement)).rowcount == 1
