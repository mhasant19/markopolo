"""Checks what happens to a message that arrives before, on or after its turn."""

import pytest

from src.modules.conversations.domain.conversation_rules import find_next_seq, must_be_skipped


@pytest.mark.parametrize(
    ("seq", "next_seq", "is_late"),
    [(1, 1, False), (3, 1, False), (1, 3, True), (1, 2, True)],
)
@pytest.mark.parametrize("action", ["cancellation", "address_change", "refund_request"])
def test_late_change_is_skipped(action: str, seq: int, next_seq: int, is_late: bool) -> None:
    assert must_be_skipped(action, seq, next_seq) is is_late


@pytest.mark.parametrize("intent", ["order_lookup", "policy_question", "handover", "other"])
def test_late_question_is_not_skipped(intent: str) -> None:
    assert not must_be_skipped(intent, seq=1, next_seq=3)


@pytest.mark.parametrize(("seq", "next_seq", "expected"), [(1, 1, 2), (3, 1, 4), (1, 3, 3)])
def test_next_expected_seq(seq: int, next_seq: int, expected: int) -> None:
    assert find_next_seq(seq, next_seq) == expected
