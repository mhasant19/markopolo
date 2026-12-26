"""Checks what a judge is shown, and what it is never shown."""

from dataclasses import asdict, replace
from datetime import date

from src.modules.policies.domain.policy_question import OrderDetails, PolicyQuestion
from src.modules.policies.domain.policy_words import PolicyAction
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.row_builders import build_order


def build_refund_question() -> PolicyQuestion:
    """Ask about a refund of Aurora ORD-2001."""

    order = build_order()

    return PolicyQuestion(
        policy_text=POLICY_VERSIONS["aurora", 2]["body"],
        action=PolicyAction.REFUND,
        order=OrderDetails(
            item=order.item,
            quantity=order.qty,
            total_bdt=order.total_bdt,
            order_date=order.order_date,
            status=order.status,
            payment=order.payment,
        ),
        refund_reason="damaged",
        message_date=date(2026, 12, 20),
    )


def test_refund_question_holds_the_order_and_the_reason_but_not_the_phone() -> None:
    question = build_refund_question()

    assert question.order.item == "Jamdani saree"
    assert question.order.order_date == date(2026, 12, 12)
    assert question.refund_reason == "damaged"
    assert build_order().phone not in str(asdict(question))


def test_order_is_described_with_its_unknown_delivery_date() -> None:
    assert build_refund_question().order.describe().splitlines() == [
        "Item: Jamdani saree",
        "Quantity: 1",
        "Total: BDT 6800",
        "Order date: 2026-12-12",
        "Status: delivered",
        "Payment method: bkash",
        "Delivery date: not known",
    ]


def test_missing_order_date_is_described_as_not_known() -> None:
    order_without_date = replace(build_refund_question().order, order_date=None)

    assert "Order date: not known" in order_without_date.describe()
