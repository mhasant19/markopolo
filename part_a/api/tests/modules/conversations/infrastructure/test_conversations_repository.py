"""Checks that a message is stored once, and that one customer is handled at a time."""

import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import select

from src.modules.conversations.infrastructure.conversations_models import (
    Action,
    Conversation,
    Event,
    Handover,
)
from src.modules.conversations.infrastructure.conversations_repository import (
    ConversationsRepository,
)
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_event

PHONE = "+8801711000001"
NOW = datetime(2026, 12, 21, 12, tzinfo=UTC)
EVENT: dict[str, Any] = {
    "event_id": "e01",
    "phone": PHONE,
    "seq": 1,
    "sent_at": NOW,
    "text": "hello",
}


async def test_event_sent_twice_at_once_is_stored_once(
    open_tenant_session: OpenTenantSession,
) -> None:
    async def store() -> bool:
        session = await open_tenant_session("aurora")
        is_new = await ConversationsRepository(session).insert_event_unless_exists(**EVENT)
        await session.commit()
        return is_new

    assert sorted(await asyncio.gather(store(), store())) == [False, True]


async def test_lock_makes_only_the_same_customer_wait(
    open_tenant_session: OpenTenantSession,
) -> None:
    first_session = await open_tenant_session("aurora")
    second = ConversationsRepository(await open_tenant_session("aurora"))
    third = ConversationsRepository(await open_tenant_session("aurora"))
    await ConversationsRepository(first_session).lock_customer("aurora", PHONE)

    waiting = asyncio.create_task(second.lock_customer("aurora", PHONE))

    # Another customer, and the same phone at another brand, are not held up.
    async with asyncio.timeout(5):
        await third.lock_customer("aurora", "+8801711000002")
        await third.lock_customer("bytekart", PHONE)

    with pytest.raises(TimeoutError):
        async with asyncio.timeout(0.3):
            await asyncio.shield(waiting)

    await first_session.commit()

    async with asyncio.timeout(5):
        await waiting


async def test_finished_event_keeps_its_reply(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    session.add(build_event())
    await session.commit()

    await ConversationsRepository(session).finish_event("e01", {"reply": "হ্যালো"}, NOW)
    await session.commit()

    event = await (await open_tenant_session("aurora")).scalar(select(Event))
    assert (event.status, event.reply, event.finished_at) == ("done", {"reply": "হ্যালো"}, NOW)


async def test_customer_has_one_next_seq(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    conversations_repository = ConversationsRepository(session)

    await conversations_repository.set_next_seq(PHONE, 2)
    await conversations_repository.set_next_seq(PHONE, 5)

    conversations = (await session.scalars(select(Conversation))).all()
    assert [(row.phone, row.next_seq) for row in conversations] == [(PHONE, 5)]


async def test_action_and_handover_are_stored(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    session.add(build_event())
    await session.flush()
    conversations_repository = ConversationsRepository(session)

    await conversations_repository.insert_action(
        event_id="e01", type="cancellation", outcome="executed", order_id="ORD-2001"
    )
    await conversations_repository.insert_handover(event_id="e01", phone=PHONE, reason="late")

    action = await session.scalar(select(Action))
    handover = await session.scalar(select(Handover))
    assert (action.type, action.outcome, action.arguments) == ("cancellation", "executed", {})
    assert (handover.reason, handover.status) == ("late", "open")


async def test_handover_is_closed_once(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    handover = Handover(event_id="e01", phone=PHONE, reason="late")
    session.add(handover)
    await session.flush()
    conversations_repository = ConversationsRepository(session)

    first = await conversations_repository.close_handover(handover.id, NOW)
    second = await conversations_repository.close_handover(handover.id, NOW)

    await session.refresh(handover)
    assert (first, second) == (True, False)
    assert (handover.status, handover.closed_at) == ("closed", NOW)
