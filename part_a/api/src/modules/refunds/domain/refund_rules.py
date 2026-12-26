"""The rules about refunds that hold for every brand, whatever its policy says."""

from enum import Enum, auto

from src.config.constants import REFUND_APPROVAL_LIMIT_BDT, REFUND_RETRY_MAX_WAIT_SECONDS
from src.modules.orders.domain.order_words import OrderStatus, PaymentMethod
from src.modules.policies.domain.policy_words import PolicyOutcome
from src.modules.refunds.domain.refund_words import RefundStatus

# A status that is not a key is final: nothing moves out of it.
_ALLOWED_MOVES = {
    RefundStatus.PENDING_APPROVAL: {RefundStatus.APPROVED, RefundStatus.REJECTED},
    RefundStatus.APPROVED: {RefundStatus.SENDING, RefundStatus.NEEDS_HUMAN},
    # From sending to sending is another attempt after one that did not settle the refund.
    RefundStatus.SENDING: {
        RefundStatus.SENDING,
        RefundStatus.SUCCEEDED,
        RefundStatus.NEEDS_HUMAN,
    },
}


class Refundability(Enum):
    YES = auto()
    NO = auto()
    NEEDS_HUMAN = auto()


def find_statuses_before(new_status: RefundStatus) -> list[RefundStatus]:
    """Return the statuses from which a refund may move to the new one."""

    return [status for status, targets in _ALLOWED_MOVES.items() if new_status in targets]


def check_refundability(order_status: str, payment: str) -> Refundability:
    """Return whether an order can be refunded at all. No policy states this."""

    if order_status == OrderStatus.DELIVERED:
        return Refundability.YES

    # The customer may have paid and be owed the money, but the order data does not say.
    if order_status == OrderStatus.CANCELLED and payment != PaymentMethod.CASH_ON_DELIVERY:
        return Refundability.NEEDS_HUMAN

    return Refundability.NO


def choose_first_status(policy_outcome: PolicyOutcome, amount_bdt: int) -> RefundStatus | None:
    """Return the status a new refund starts in, or None when there must be no refund."""

    if policy_outcome == PolicyOutcome.REFUSED:
        return None

    if policy_outcome == PolicyOutcome.ALLOWED and amount_bdt <= REFUND_APPROVAL_LIMIT_BDT:
        return RefundStatus.APPROVED

    return RefundStatus.PENDING_APPROVAL


def build_idempotency_key(tenant: str, order_id: str) -> str:
    """Return the key every payment attempt for this order carries.

    It never changes for an order, so the provider can recognise a repeat.
    """

    return f"refund:{tenant}:{order_id}"


def compute_wait_seconds(attempt_number: int) -> int:
    """Return how long to wait after this attempt: 1, 2, 4, 8 and so on, up to the limit."""

    return min(2 ** (attempt_number - 1), REFUND_RETRY_MAX_WAIT_SECONDS)
