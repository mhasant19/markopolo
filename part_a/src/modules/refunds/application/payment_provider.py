"""What the refunds module needs from the client's payment provider."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from enum import StrEnum


class PaymentStatus(StrEnum):
    # The provider holds a refund for the order.
    PAID = "paid"
    # The provider holds none, so it is safe to try again.
    NOT_PAID = "not_paid"
    # No clear answer arrived. The money may or may not have moved.
    UNKNOWN = "unknown"
    # The provider will never accept this request.
    REJECTED = "rejected"


@dataclass(frozen=True, kw_only=True)
class PaymentResult:
    status: PaymentStatus
    # The provider's own id. Set only when the status is `paid`.
    refund_id: str | None = None
    # What went wrong. Empty when the status is `paid`.
    error: str | None = None


class PaymentProvider(ABC):
    """Both operations tell a failure by the result's status, and never raise."""

    @abstractmethod
    async def find_refund(self, tenant: str, order_id: str) -> PaymentResult:
        """Ask whether the provider already holds a refund. This is never `rejected`."""

    @abstractmethod
    async def send_refund(
        self, *, tenant: str, order_id: str, amount_bdt: int, idempotency_key: str
    ) -> PaymentResult:
        """Ask the provider to pay the money back."""
