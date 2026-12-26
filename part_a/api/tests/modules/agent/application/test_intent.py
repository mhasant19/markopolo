"""Checks what is accepted from the model, and what is corrected before code acts on it."""

from typing import Any

import pytest
from pydantic import ValidationError

from src.modules.agent.application.intent import Intent, check_intent

OWN_ORDER_IDS = {"ORD-2001"}


def build_intent(**values: Any) -> Intent:
    return Intent.model_validate({"language": "english", "intent": "order_lookup"} | values)


@pytest.mark.parametrize(
    ("order_id", "is_not_found"),
    [("ORD-2001", False), ("ord-2001", False), ("ORD-1000", True), (None, False)],
)
def test_only_an_own_order_is_found(order_id: str | None, is_not_found: bool) -> None:
    checked = check_intent(build_intent(order_id=order_id), OWN_ORDER_IDS)

    assert checked.is_order_not_found is is_not_found


@pytest.mark.parametrize(
    ("intent", "refund_reason", "expected"),
    [
        ("refund_request", None, "other"),
        ("refund_request", "damaged", "damaged"),
        ("order_lookup", None, None),
    ],
)
def test_refund_without_a_reason(
    intent: str, refund_reason: str | None, expected: str | None
) -> None:
    proposed = build_intent(intent=intent, refund_reason=refund_reason)

    assert check_intent(proposed, OWN_ORDER_IDS).intent.refund_reason == expected


def test_blank_texts_count_as_missing() -> None:
    intent = build_intent(order_id="", new_address="  ", refund_reason="", policy_answer="")

    assert intent == build_intent()


@pytest.mark.parametrize(
    "values", [{"intent": "delete_everything"}, {"language": "hindi"}, {"refund_reason": "greed"}]
)
def test_unknown_words_are_refused(values: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        build_intent(**values)
