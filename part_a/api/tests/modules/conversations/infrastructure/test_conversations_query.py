"""Checks that each read returns the right rows in the right order."""

from datetime import UTC, datetime, timedelta
from uuid import uuid4

from src.modules.conversations.infrastructure.conversations_models import (
    Action,
    Conversation,
    Handover,
)
from src.modules.conversations.infrastructure.conversations_query import ConversationsQuery
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_event

PHONE = "+8801711000001"
OTHER_PHONE = "+8801711000002"
NOW = datetime(2026, 12, 21, 12, tzinfo=UTC)


async def test_event_is_read_as_it_is_now(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    event = build_event()
    session.add(event)
    await session.commit()

    other_session = await open_tenant_session("aurora")
    other_query = ConversationsQuery(other_session)
    (await other_query.find_event_for_update("e01")).status = "done"
    await other_session.commit()

    conversations_query = ConversationsQuery(session)
    assert (await conversations_query.find_event_for_update("e01")).status == "done"
    assert await conversations_query.find_event_for_update("e02") is None


async def test_next_seq(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    session.add(Conversation(phone=PHONE, next_seq=4))
    await session.flush()

    assert await ConversationsQuery(session).find_next_seq(PHONE) == 4
    assert await ConversationsQuery(session).find_next_seq(OTHER_PHONE) == 1


async def test_recent_texts_are_the_customers_last_answered_ones(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    session.add_all(
        [
            build_event(event_id="e1", seq=1, text="first", status="done"),
            # Arrived in the wrong order.
            build_event(event_id="e3", seq=3, text="third", status="done"),
            build_event(event_id="e2", seq=2, text="second", status="done"),
            build_event(event_id="e4", seq=4, text="not answered yet"),
            build_event(event_id="e5", seq=5, text="of another", status="done", phone=OTHER_PHONE),
        ]
    )
    await session.flush()

    texts = await ConversationsQuery(session).find_recent_texts(PHONE, limit=2)

    assert texts == ["second", "third"]


async def test_newest_change_of_the_customer(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    session.add_all(
        [
            build_event(event_id="e1"),
            build_event(event_id="e2"),
            build_event(event_id="e3"),
            build_event(event_id="e4", phone=OTHER_PHONE),
        ]
    )
    await session.flush()

    actions = {
        "e1": "address_change",
        "e2": "cancellation",
        "e3": "order_lookup",
        "e4": "cancellation",
    }

    for minute, (event_id, action_type) in enumerate(actions.items()):
        session.add(
            Action(
                event_id=event_id,
                type=action_type,
                outcome="executed",
                created_at=NOW + timedelta(minutes=minute),
            )
        )

    await session.flush()
    conversations_query = ConversationsQuery(session)

    assert (await conversations_query.find_newest_change(PHONE)).event_id == "e2"
    assert await conversations_query.find_newest_change("+8801711000003") is None


async def test_what_is_still_pending(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    session.add_all(
        [
            build_event(event_id="newer", received_at=NOW),
            build_event(event_id="older", received_at=NOW - timedelta(minutes=1)),
            build_event(event_id="answered", status="done"),
            Handover(event_id="open", phone=PHONE, reason="asked for a human"),
            Handover(event_id="closed", phone=PHONE, reason="late", status="closed"),
        ]
    )
    await session.flush()
    conversations_query = ConversationsQuery(session)

    events = await conversations_query.find_unfinished_events()
    handovers = await conversations_query.find_open_handovers()

    assert [event.event_id for event in events] == ["older", "newer"]
    assert [handover.event_id for handover in handovers] == ["open"]


async def test_handover_is_found_by_its_id(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    handover = Handover(event_id="e1", phone=PHONE, reason="asked for a human")
    session.add(handover)
    await session.flush()
    conversations_query = ConversationsQuery(session)

    assert (await conversations_query.find_handover(handover.id)).event_id == "e1"
    assert await conversations_query.find_handover(uuid4()) is None


async def test_messages_of_the_period_are_summarised(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    session.add_all(
        [
            build_event(
                event_id="fast",
                status="done",
                reply={"degraded": False},
                received_at=NOW,
                finished_at=NOW + timedelta(seconds=1),
            ),
            build_event(
                event_id="slow",
                status="done",
                reply={"degraded": True},
                received_at=NOW,
                finished_at=NOW + timedelta(seconds=5),
            ),
            build_event(event_id="without a reply", received_at=NOW),
            build_event(
                event_id="before the period",
                status="done",
                reply={"degraded": True},
                received_at=NOW - timedelta(hours=2),
                finished_at=NOW,
            ),
        ]
    )
    await session.flush()

    summary = await ConversationsQuery(session).summarise_messages(NOW - timedelta(hours=1))

    assert summary._asdict() == {
        "message_count": 3,
        "degraded_message_count": 1,
        "average_wait_ms": 3000,
        # Between the two waits, 1000 and 5000.
        "p95_wait_ms": 4800,
    }


async def test_failed_and_stuck_messages_are_counted(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    failure = "the message failed with KeyError"
    session.add_all(
        [
            Handover(event_id="failed", phone=PHONE, reason=failure, created_at=NOW),
            Handover(event_id="asked", phone=PHONE, reason="asked for a human", created_at=NOW),
            Handover(
                event_id="failed before the period",
                phone=PHONE,
                reason=failure,
                created_at=NOW - timedelta(hours=2),
            ),
            build_event(event_id="stuck", received_at=NOW - timedelta(minutes=10)),
            build_event(event_id="just arrived", received_at=NOW),
            build_event(
                event_id="answered", status="done", received_at=NOW - timedelta(minutes=10)
            ),
        ]
    )
    await session.flush()
    conversations_query = ConversationsQuery(session)

    assert await conversations_query.count_failed_messages(NOW - timedelta(hours=1)) == 1
    assert await conversations_query.count_stuck_messages(NOW - timedelta(minutes=5)) == 1
