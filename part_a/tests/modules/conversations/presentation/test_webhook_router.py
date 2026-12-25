"""Checks what the webhook accepts, and that nothing is stored for what it refuses."""

from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from src.modules.conversations.infrastructure.conversations_models import Event
from tests.conftest import TEST_ADMIN_PASSWORD, TEST_WEBHOOK_KEY, OpenTenantSession
from tests.fixtures.fake_intent_reader import FakeIntentReader
from tests.fixtures.order_fixtures import ORDERS
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.row_builders import build_order, build_policy

SIGNED = {"X-Webhook-Key": TEST_WEBHOOK_KEY}
MESSAGE: dict[str, Any] = {
    "event_id": "e01",
    "tenant": "aurora",
    "from": "+8801711000001",
    "seq": 1,
    "sent_at": "2026-12-21T10:00:00+06:00",
    "text": "where is my saree",
}


@pytest.fixture
async def reader(application: FastAPI, open_tenant_session: OpenTenantSession) -> FakeIntentReader:
    """Aurora with its policy and one order, and a reader that knows one message."""

    session = await open_tenant_session("aurora")
    session.add_all(
        [
            build_policy(**POLICY_VERSIONS["aurora", 2]),
            build_order(**ORDERS["aurora_saree"].values),
        ]
    )
    await session.commit()

    reader = FakeIntentReader({MESSAGE["text"]: {"intent": "order_lookup", "order_id": "ORD-2001"}})
    application.state.intent_reader = reader

    return reader


@pytest.mark.parametrize("phone", ["+8801711000001", "01711000001", "880 1711-000001"])
async def test_message_is_answered(
    client: TestClient, reader: FakeIntentReader, phone: str
) -> None:
    response = client.post("/webhook", json=MESSAGE | {"from": phone}, headers=SIGNED)

    assert response.status_code == 200
    assert response.json() == {
        "event_id": "e01",
        "reply": "Your order ORD-2001 (Jamdani saree) is delivered.",
        "language": "english",
        "action": {"type": "order_lookup", "outcome": "executed", "order_id": "ORD-2001"},
        "handover": False,
        "duplicate": False,
        "policy_version": 2,
        "degraded": False,
    }


async def test_message_without_the_key_leaves_no_trace(
    client: TestClient, reader: FakeIntentReader, open_tenant_session: OpenTenantSession
) -> None:
    for headers in ({}, {"X-Webhook-Key": "wrong"}, {"X-Webhook-Key": TEST_ADMIN_PASSWORD}):
        assert client.post("/webhook", json=MESSAGE, headers=headers).status_code == 401

    assert (await (await open_tenant_session("aurora")).scalars(select(Event))).all() == []
    assert reader.messages_read == []

    reply = client.post("/webhook", json=MESSAGE, headers=SIGNED).json()
    assert (reply["action"]["outcome"], reply["duplicate"]) == ("executed", False)


@pytest.mark.parametrize(
    ("changes", "error"),
    [
        ({"tenant": "unknown"}, "unknown_tenant"),
        ({"tenant": "public"}, "unknown_tenant"),
        ({"from": "+14155550100"}, "invalid_request"),
        ({"text": "x" * 4_001}, "invalid_request"),
        ({"text": ""}, "invalid_request"),
        ({"text": "a\x00b"}, "invalid_request"),
        ({"event_id": ""}, "invalid_request"),
        ({"event_id": "e" * 201}, "invalid_request"),
        ({"seq": 0}, "invalid_request"),
        ({"seq": "1"}, "invalid_request"),
        ({"seq": 2**31}, "invalid_request"),
        ({"sent_at": "2026-12-21T10:00:00"}, "invalid_request"),
    ],
)
async def test_bad_message_is_refused(
    client: TestClient, reader: FakeIntentReader, changes: dict[str, Any], error: str
) -> None:
    response = client.post("/webhook", json=MESSAGE | changes, headers=SIGNED)

    assert (response.status_code, response.json()["error"]) == (422, error)
    assert reader.messages_read == []


async def test_longest_message_is_accepted(client: TestClient, reader: FakeIntentReader) -> None:
    response = client.post("/webhook", json=MESSAGE | {"text": "ক" * 4_000}, headers=SIGNED)

    assert response.status_code == 200
