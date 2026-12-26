"""The data the orders service returns."""

from dataclasses import asdict, dataclass
from datetime import date
from typing import Any

from src.modules.orders.domain.order_words import OrderChangeOutcome
from src.modules.policies.domain.policy_decision import PolicyDecision
from src.modules.policies.domain.policy_question import OrderDetails


@dataclass(frozen=True, kw_only=True)
class OrderDTO:
    """One order of a customer."""

    order_id: str
    item: str
    quantity: int
    total_bdt: int
    # None when the date is not known.
    order_date: date | None
    status: str
    payment: str
    # Its status and total may be wrong, so neither may be told to the customer.
    is_untrusted: bool

    def to_order_details(self) -> OrderDetails:
        """Return the part of the order that the policy judges may see."""

        return OrderDetails(
            item=self.item,
            quantity=self.quantity,
            total_bdt=self.total_bdt,
            order_date=self.order_date,
            status=self.status,
            payment=self.payment,
        )

    def to_audit_inputs(self) -> dict[str, Any]:
        """Return what a decision about this order was based on, in a shape JSON can hold."""

        details = asdict(self.to_order_details())
        details["order_date"] = str(self.order_date) if self.order_date else None

        return {"order_id": self.order_id, "status_seen": self.status, "order": details}


@dataclass(frozen=True, kw_only=True)
class OrderChangeDTO:
    """What came of a request to change an order."""

    outcome: OrderChangeOutcome
    # As it was before the change. None when the customer has no such order.
    order: OrderDTO | None = None
    # None when the policy was not consulted.
    policy_decision: PolicyDecision | None = None
