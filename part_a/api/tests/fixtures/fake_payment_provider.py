"""A payment provider for tests. It moves no money."""

from src.modules.refunds.application.payment_provider import (
    PaymentProvider,
    PaymentResult,
    PaymentStatus,
)

PAID = PaymentResult(status=PaymentStatus.PAID, refund_id="provider-1")
NOT_PAID = PaymentResult(status=PaymentStatus.NOT_PAID, error="status 500")
UNKNOWN = PaymentResult(status=PaymentStatus.UNKNOWN, error="timeout")
REJECTED = PaymentResult(status=PaymentStatus.REJECTED, error="status 400")


class FakePaymentProvider(PaymentProvider):
    """Gives one scripted result per refund sent, and records what was asked.

    Until `holds_refund` is set, it says that it holds no refund.
    """

    def __init__(self, *script: PaymentResult) -> None:
        self._script = list(script)
        self.holds_refund = False
        self.lookup_result: PaymentResult | None = None
        self.sent: list[dict[str, object]] = []

    async def find_refund(self, tenant: str, order_id: str) -> PaymentResult:
        if self.lookup_result is not None:
            return self.lookup_result

        return PAID if self.holds_refund else NOT_PAID

    async def send_refund(self, **request: object) -> PaymentResult:
        self.sent.append(request)

        return self._script.pop(0)
