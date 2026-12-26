"""Checks the rules about refunds that no policy states."""

import pytest

from src.modules.policies.domain.policy_words import PolicyOutcome
from src.modules.refunds.domain.refund_rules import (
    Refundability,
    build_idempotency_key,
    check_refundability,
    choose_first_status,
    compute_wait_seconds,
    find_statuses_before,
)
from src.modules.refunds.domain.refund_words import RefundStatus


def test_only_the_named_moves_are_allowed() -> None:
    allowed_moves = {
        (str(old_status), str(new_status))
        for new_status in RefundStatus
        for old_status in find_statuses_before(new_status)
    }

    assert allowed_moves == {
        ("pending_approval", "approved"),
        ("pending_approval", "rejected"),
        ("approved", "sending"),
        ("approved", "needs_human"),
        ("sending", "sending"),
        ("sending", "succeeded"),
        ("sending", "needs_human"),
    }


@pytest.mark.parametrize(
    ("order_status", "payment", "expected"),
    [
        ("delivered", "cod", Refundability.YES),
        ("placed", "cod", Refundability.NO),
        ("packed", "bkash", Refundability.NO),
        ("shipped", "card", Refundability.NO),
        ("cancelled", "cod", Refundability.NO),
        ("cancelled", "card", Refundability.NEEDS_HUMAN),
        ("cancelled", "bkash", Refundability.NEEDS_HUMAN),
    ],
)
def test_which_orders_can_be_refunded(
    order_status: str, payment: str, expected: Refundability
) -> None:
    assert check_refundability(order_status, payment) is expected


@pytest.mark.parametrize(
    ("policy_outcome", "amount_bdt", "expected"),
    [
        ("refused", 100, None),
        ("needs_human", 100, "pending_approval"),
        ("allowed", 2000, "approved"),
        ("allowed", 2001, "pending_approval"),
    ],
)
def test_first_status(policy_outcome: str, amount_bdt: int, expected: str | None) -> None:
    assert choose_first_status(PolicyOutcome(policy_outcome), amount_bdt) == expected


def test_idempotency_key_never_changes_for_an_order() -> None:
    assert build_idempotency_key("aurora", "ORD-2001") == "refund:aurora:ORD-2001"


def test_wait_doubles_up_to_a_minute() -> None:
    waits = [compute_wait_seconds(attempt_number) for attempt_number in range(1, 9)]

    assert waits == [1, 2, 4, 8, 16, 32, 60, 60]
