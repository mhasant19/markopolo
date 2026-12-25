"""Checks that every sentence can be sent in every language."""

import pytest

from src.modules.agent.application.intent import Language
from src.modules.agent.application.reply_templates import (
    TemplateName,
    describe_status,
    render_reply,
)
from src.modules.orders.domain.order_words import OrderStatus

BLANKS = {
    "order_id": "ORD-2001",
    "item": "Jamdani saree",
    "status": "delivered",
    "amount": "6,800",
    "orders": "ORD-2001 Jamdani saree: delivered",
}

# Each of these sends the customer to a human, so it must say who will reply.
WORDS_FOR_THE_TEAM = {Language.ENGLISH: "team", Language.BANGLISH: "team", Language.BANGLA: "টিম"}


@pytest.mark.parametrize("language", Language)
@pytest.mark.parametrize("name", TemplateName)
def test_every_sentence_exists_and_can_be_filled(name: TemplateName, language: Language) -> None:
    reply = render_reply(name, language, **BLANKS)

    assert reply
    assert "{" not in reply


@pytest.mark.parametrize("language", Language)
@pytest.mark.parametrize(
    "name",
    [
        TemplateName.REFUND_PENDING_APPROVAL,
        TemplateName.NEEDS_HUMAN,
        TemplateName.HANDOVER_OPENED,
        TemplateName.LATE_MESSAGE,
        TemplateName.SOMETHING_WENT_WRONG,
    ],
)
def test_customer_is_told_that_the_team_replies(name: TemplateName, language: Language) -> None:
    assert WORDS_FOR_THE_TEAM[language] in render_reply(name, language, **BLANKS)


@pytest.mark.parametrize("language", Language)
def test_order_that_is_not_found_is_not_described(language: Language) -> None:
    """The customer may have named someone else's order, so nothing about it is repeated."""

    reply = render_reply(TemplateName.ORDER_NOT_FOUND, language, **BLANKS)

    assert not any(value in reply for value in BLANKS.values())


@pytest.mark.parametrize("language", Language)
@pytest.mark.parametrize("status", [status for status in OrderStatus if status != "unknown"])
def test_every_known_status_has_words(status: OrderStatus, language: Language) -> None:
    assert describe_status(status, language)
