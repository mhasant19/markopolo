"""Checks which orders code may act on."""

import pytest

from src.modules.orders.domain.order_rules import can_still_change, is_untrusted_order


@pytest.mark.parametrize(
    ("status", "total_bdt", "expected"),
    [
        ("unknown", 1450, True),
        ("delivered", -13600, True),
        ("placed", 0, True),
        ("placed", 1, False),
    ],
)
def test_untrusted_orders(status: str, total_bdt: int, expected: bool) -> None:
    assert is_untrusted_order(status, total_bdt) is expected


@pytest.mark.parametrize(
    ("status", "expected"),
    [
        ("placed", True),
        ("packed", True),
        ("shipped", True),
        ("delivered", False),
        ("cancelled", False),
    ],
)
def test_orders_that_can_still_change(status: str, expected: bool) -> None:
    assert can_still_change(status) is expected
