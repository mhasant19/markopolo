"""Checks what is stored and answered for messages that repeat, race, arrive late or fail."""

import asyncio
from datetime import UTC, datetime
from typing import Any

import pytest
from sqlalchemy import select

from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.conversations.application.conversations_dto import (
    IncomingMessage,
    WebhookReplyDTO,
)
from src.modules.conversations.application.message_service import MessageService
from src.modules.conversations.infrastructure.conversations_models import (
    Action,
    Conversation,
    Event,
    Handover,
)
from src.modules.orders.infrastructure.orders_models import Order
from src.shared.domain.errors import ConflictError
from tests.conftest import OpenTenantSession
from tests.fixtures.fake_intent_reader import FakeIntentReader
from tests.fixtures.fake_policy_judge import FakePolicyCheck
from tests.fixtures.order_fixtures import ORDERS
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.row_builders import build_event, build_order, build_policy

SENT_AT = datetime(2026, 12, 21, 4, tzinfo=UTC)
STATUS = "where is ORD-9001"
CANCEL = "cancel ORD-9001"
CHANGE_ADDRESS = "send ORD-9001 to House 7"
TAKE_BACK = "don't cancel"
UNREADABLE = "amar order kobe asbe"

INTENTS: dict[str, dict[str, Any]] = {
    STATUS: {"intent": "order_lookup", "order_id": "ORD-9001"},
    CANCEL: {"intent": "cancellation", "order_id": "ORD-9001"},
    CHANGE_ADDRESS: {
        "intent": "address_change",
        "order_id": "ORD-9001",
        "new_address": "House 7",
    },
    TAKE_BACK: {"intent": "other", "withdraws_previous_request": True},
}


class Shop:
    """ByteKart with its policy and one placed order, open for messages."""

    phone = ORDERS["bytekart_placed"].values["phone"]

    def __init__(self, open_tenant_session: OpenTenantSession) -> None:
        self._open_tenant_session = open_tenant_session
        self.reader = FakeIntentReader(INTENTS)

    async def send(
        self, text: str, event_id: str = "e1", seq: int = 1, phone: str | None = None
    ) -> WebhookReplyDTO:
        """Send one message in its own session, as each request has its own."""

        service = await self.open_service()

        return await service.handle(
            IncomingMessage(
                event_id=event_id, phone=phone or self.phone, seq=seq, sent_at=SENT_AT, text=text
            )
        )

    async def open_service(self) -> MessageService:
        return MessageService(
            session=await self._open_tenant_session("bytekart"),
            tenant="bytekart",
            intent_reader=self.reader,
            policy_check_service=FakePolicyCheck("allowed").service,
        )

    async def store(self, *rows: Any) -> None:
        session = await self._open_tenant_session("bytekart")
        session.add_all(rows)
        await session.commit()

    async def read(self, model: type) -> list[Any]:
        session = await self._open_tenant_session("bytekart")

        return list(await session.scalars(select(model)))


@pytest.fixture
async def shop(open_tenant_session: OpenTenantSession) -> Shop:
    shop = Shop(open_tenant_session)
    await shop.store(
        build_policy(**POLICY_VERSIONS["bytekart", 1]),
        build_order(**ORDERS["bytekart_placed"].values),
    )

    return shop


async def test_reply_is_stored_with_everything_it_rests_on(shop: Shop) -> None:
    reply = await shop.send(STATUS)

    assert reply.model_dump() == {
        "event_id": "e1",
        "reply": "Your order ORD-9001 (27-inch monitor) is placed.",
        "language": "english",
        "action": {"type": "order_lookup", "outcome": "executed", "order_id": "ORD-9001"},
        "handover": False,
        "duplicate": False,
        "policy_version": 1,
        "degraded": False,
    }

    [event] = await shop.read(Event)
    assert (event.status, event.reply) == ("done", reply.model_dump(mode="json"))

    [action] = await shop.read(Action)
    assert (action.type, action.outcome, action.policy_version) == ("order_lookup", "executed", 1)

    [entry] = await shop.read(AuditEntry)
    assert (entry.actor_type, entry.actor_name) == ("model", "fake/reader, reader prompt v1")
    assert (entry.decision, entry.policy_version, entry.latency_ms) == ("executed", 1, 10)
    assert entry.inputs["message"] == STATUS
    assert entry.inputs["order_ids_shown"] == ["ORD-9001"]
    assert entry.inputs["intent"]["intent"] == "order_lookup"


@pytest.mark.parametrize("at_the_same_moment", [True, False])
async def test_repeated_message_is_answered_once(shop: Shop, at_the_same_moment: bool) -> None:
    if at_the_same_moment:
        replies = await asyncio.gather(shop.send(STATUS), shop.send(STATUS))
    else:
        replies = [await shop.send(STATUS), await shop.send(STATUS)]

    assert sorted(reply.duplicate for reply in replies) == [False, True]
    assert replies[0].reply == replies[1].reply

    for model in (Event, Action, AuditEntry):
        assert len(await shop.read(model)) == 1


async def test_event_id_of_another_customer_gives_no_reply(shop: Shop) -> None:
    await shop.send(STATUS)

    with pytest.raises(ConflictError):
        await shop.send(STATUS, phone="+8801711000099")


async def test_older_request_that_arrives_late_is_not_carried_out(shop: Shop) -> None:
    await shop.send(CHANGE_ADDRESS, "e2", seq=2)
    late_reply = await shop.send(CANCEL, "e1", seq=1)

    assert (late_reply.action.outcome, late_reply.handover) == ("skipped_late", True)

    [order] = await shop.read(Order)
    assert (order.status, order.address) == ("placed", "House 7")

    [conversation] = await shop.read(Conversation)
    assert conversation.next_seq == 3


async def test_customer_takes_back_a_cancellation(shop: Shop) -> None:
    await shop.send(CANCEL, "e1", seq=1)
    reply = await shop.send(TAKE_BACK, "e2", seq=2)

    [order] = await shop.read(Order)
    [handover] = await shop.read(Handover)
    assert order.status == "cancelled"
    assert reply.handover is True
    assert "took back" in handover.reason
    # The reader is shown what the customer wrote before.
    assert shop.reader.messages_read[1].recent_messages == (CANCEL,)


async def test_message_that_fails_goes_to_a_human(shop: Shop) -> None:
    # The fake reader knows no intent for this text and raises an error.
    reply = await shop.send(UNREADABLE)

    assert (reply.handover, reply.language, reply.action) == (True, "banglish", None)
    assert "somossa" in reply.reply

    [event] = await shop.read(Event)
    [handover] = await shop.read(Handover)
    assert event.status == "done"
    assert handover.reason == "the message failed with KeyError"
    assert (await shop.send(UNREADABLE)).duplicate is True


async def test_stored_message_without_a_reply_can_be_answered(shop: Shop) -> None:
    await shop.store(build_event(event_id="e1", phone=shop.phone, text=STATUS, sent_at=SENT_AT))

    service = await shop.open_service()
    reply = await service.answer("e1", shop.phone)

    assert reply.action.outcome == "executed"
    assert (await shop.read(Event))[0].status == "done"


async def test_same_order_id_and_phone_at_another_brand(
    shop: Shop, open_tenant_session: OpenTenantSession
) -> None:
    session = await open_tenant_session("aurora")
    session.add(build_order(**ORDERS["bytekart_placed"].values | {"item": "Silk scarf"}))
    await session.commit()

    reply = await shop.send(STATUS)

    assert "27-inch monitor" in reply.reply
    assert "Silk scarf" not in reply.reply
