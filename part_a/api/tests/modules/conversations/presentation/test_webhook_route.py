"""Checks that the customer gets a reply when the webhook fails before it can answer."""

import pytest
from fastapi.testclient import TestClient

from src.modules.conversations.infrastructure.conversations_repository import (
    ConversationsRepository,
)
from tests.conftest import TEST_WEBHOOK_KEY

MESSAGE = {
    "event_id": "e01",
    "tenant": "aurora",
    "from": "+8801711000001",
    "seq": 1,
    "sent_at": "2026-12-21T10:00:00+06:00",
}


@pytest.mark.parametrize(
    ("text", "language", "words"),
    [
        ("where is my saree", "english", "send it again"),
        ("amar saree kothay", "banglish", "abar pathan"),
        ("আমার শাড়ি কোথায়", "bangla", "আবার পাঠান"),
    ],
)
def test_message_that_cannot_be_stored_gets_a_reply(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, text: str, language: str, words: str
) -> None:
    async def fail(*_: object, **__: object) -> None:
        raise RuntimeError("the database is gone")

    monkeypatch.setattr(ConversationsRepository, "insert_event_unless_exists", fail)

    response = client.post(
        "/webhook", json=MESSAGE | {"text": text}, headers={"X-Webhook-Key": TEST_WEBHOOK_KEY}
    )

    assert response.status_code == 503
    assert response.json()["language"] == language
    assert words in response.json()["reply"]
    assert "database" not in response.text
