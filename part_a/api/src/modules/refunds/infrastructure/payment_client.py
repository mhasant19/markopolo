"""Talks to the client's payment provider over HTTP."""

import asyncio
from typing import Any

import httpx
from pydantic import BaseModel, ValidationError

from src.config.constants import PAYMENT_CALL_TIMEOUT_SECONDS
from src.modules.refunds.application.payment_provider import (
    PaymentProvider,
    PaymentResult,
    PaymentStatus,
)

_NOTHING_WAS_PAID = (httpx.codes.TOO_MANY_REQUESTS, httpx.codes.INTERNAL_SERVER_ERROR)
_WILL_NEVER_BE_PAID = (httpx.codes.BAD_REQUEST, httpx.codes.CONFLICT)


class _ProviderRefund(BaseModel):
    refund_id: str


class _ProviderRefundList(BaseModel):
    refunds: list[_ProviderRefund]


class PaymentClient(PaymentProvider):
    """Every answer that is not perfectly clear is `unknown`, because money may have moved."""

    def __init__(self, http_client: httpx.AsyncClient, base_url: str) -> None:
        self._http_client = http_client
        # Built here so that a malformed address stops the app from starting.
        self._base_url = httpx.URL(base_url.rstrip("/"))

    async def find_refund(self, tenant: str, order_id: str) -> PaymentResult:
        response = await self._call(
            "GET", "/refunds", params={"tenant": tenant, "order_id": order_id}
        )

        if isinstance(response, PaymentResult):
            return response

        if response.status_code != httpx.codes.OK:
            return _unknown(f"status {response.status_code}")

        try:
            refunds = _ProviderRefundList.model_validate_json(response.content).refunds
        except ValidationError:
            return _unknown("the answer cannot be read")

        if not refunds:
            return PaymentResult(status=PaymentStatus.NOT_PAID, error="no refund at the provider")

        return PaymentResult(status=PaymentStatus.PAID, refund_id=refunds[0].refund_id)

    async def send_refund(
        self, *, tenant: str, order_id: str, amount_bdt: int, idempotency_key: str
    ) -> PaymentResult:
        response = await self._call(
            "POST",
            "/refund",
            json={"tenant": tenant, "order_id": order_id, "amount_bdt": amount_bdt},
            headers={"Idempotency-Key": idempotency_key},
        )

        if isinstance(response, PaymentResult):
            return response

        error = f"status {response.status_code}"

        if response.status_code in _NOTHING_WAS_PAID:
            return PaymentResult(status=PaymentStatus.NOT_PAID, error=error)

        if response.status_code in _WILL_NEVER_BE_PAID:
            return PaymentResult(status=PaymentStatus.REJECTED, error=error)

        if response.status_code != httpx.codes.OK:
            return _unknown(error)

        try:
            refund = _ProviderRefund.model_validate_json(response.content)
        except ValidationError:
            return _unknown("the answer cannot be read")

        return PaymentResult(status=PaymentStatus.PAID, refund_id=refund.refund_id)

    async def _call(self, method: str, path: str, **request: Any) -> httpx.Response | PaymentResult:
        """Return the response, or an `unknown` result when none arrived in time."""

        try:
            # The timeout of httpx is for each wait on the network. This one is for the whole.
            async with asyncio.timeout(PAYMENT_CALL_TIMEOUT_SECONDS):
                return await self._http_client.request(
                    method,
                    f"{self._base_url}{path}",
                    timeout=PAYMENT_CALL_TIMEOUT_SECONDS,
                    **request,
                )
        except (TimeoutError, httpx.HTTPError) as error:
            return _unknown(str(error) or type(error).__name__)


def _unknown(error: str) -> PaymentResult:
    return PaymentResult(status=PaymentStatus.UNKNOWN, error=error)
