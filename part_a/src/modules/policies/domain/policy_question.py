"""The question a judge is asked: does this policy allow this action on this order?

Nothing here comes from the customer's own words. The message text, the new address and the
phone number have no field, so a prompt injection has no way to reach the decision.
"""

from dataclasses import dataclass
from datetime import date

from src.modules.policies.domain.policy_words import PolicyAction


@dataclass(frozen=True, kw_only=True)
class OrderDetails:
    """The parts of an order a judge may see. The phone and the address are left out."""

    item: str
    quantity: int
    total_bdt: int
    # None when the date is not known.
    order_date: date | None
    status: str
    payment: str

    def describe(self) -> str:
        """Return the details as the lines a judge reads.

        What is missing is said out loud, so a judge does not assume it.
        """

        return "\n".join(
            [
                f"Item: {self.item}",
                f"Quantity: {self.quantity}",
                f"Total: BDT {self.total_bdt}",
                f"Order date: {self.order_date or 'not known'}",
                f"Status: {self.status}",
                f"Payment method: {self.payment}",
                # The order data has no delivery date for any order.
                "Delivery date: not known",
            ]
        )


@dataclass(frozen=True, kw_only=True)
class PolicyQuestion:
    """One action on one order, with the policy text to check it against."""

    policy_text: str
    action: PolicyAction
    order: OrderDetails
    # Set only for a refund. One of the fixed reason words, never what the customer wrote.
    refund_reason: str | None = None
    # The date the customer's message was sent.
    message_date: date
