"""Checks what is understood without a model, and that nothing can change without one."""

import pytest

from src.modules.agent.application.keyword_reader import read_by_keywords


@pytest.mark.parametrize(
    ("text", "intent", "language", "order_id"),
    [
        ("ORD-2001 er status ki?", "order_lookup", "banglish", "ORD-2001"),
        ("Order ORD-2001, full refund please", "order_lookup", "english", "ORD-2001"),
        ("Where is my order?", "order_lookup", "english", None),
        ("আমার মধুর অর্ডারটা কবে আসবে?", "order_lookup", "bangla", None),
        ("I want to talk to a human", "handover", "english", None),
        ("amar order cancel korun", "handover", "banglish", None),
        ("Change my address to House 7, Banani", "handover", "english", None),
        ("Refund my money", "handover", "english", None),
    ],
)
def test_messages_read_by_keywords(
    text: str, intent: str, language: str, order_id: str | None
) -> None:
    reading = read_by_keywords(text)

    assert (reading.intent, reading.language, reading.order_id) == (intent, language, order_id)
