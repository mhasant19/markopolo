"""Checks how the provider's answers are understood."""

import json

import httpx
import pytest

from src.modules.refunds.application.payment_provider import PaymentResult
from src.modules.refunds.infrastructure.payment_client import PaymentClient

REFUND = {"tenant": "aurora", "order_id": "ORD-2001", "amount_bdt": 6800, "refund_id": "r1"}


class ScriptedProvider:
    """Gives one answer, and records the request."""

    def __init__(self, answer: httpx.Response | httpx.HTTPError) -> None:
        self._answer = answer
        self.request: httpx.Request | None = None
        http_client = httpx.AsyncClient(transport=httpx.MockTransport(self._reply))
        self.client = PaymentClient(http_client, "http://payments.test/")

    def _reply(self, request: httpx.Request) -> httpx.Response:
        self.request = request

        if isinstance(self._answer, httpx.HTTPError):
            raise self._answer

        return self._answer

    async def send(self) -> PaymentResult:
        return await self.client.send_refund(
            tenant="aurora",
            order_id="ORD-2001",
            amount_bdt=6800,
            idempotency_key="refund:aurora:ORD-2001",
        )


async def test_refund_is_sent_with_its_key() -> None:
    provider = ScriptedProvider(httpx.Response(200, json=REFUND))

    result = await provider.send()

    assert (result.status, result.refund_id) == ("paid", "r1")
    assert (provider.request.method, provider.request.url) == (
        "POST",
        "http://payments.test/refund",
    )
    assert provider.request.headers["Idempotency-Key"] == "refund:aurora:ORD-2001"
    assert json.loads(provider.request.content) == {
        "tenant": "aurora",
        "order_id": "ORD-2001",
        "amount_bdt": 6800,
    }


@pytest.mark.parametrize(
    ("answer", "expected_status"),
    [
        (httpx.Response(429), "not_paid"),
        (httpx.Response(500), "not_paid"),
        (httpx.Response(400), "rejected"),
        (httpx.Response(409), "rejected"),
        (httpx.Response(502), "unknown"),
        (httpx.Response(200, text="<html>"), "unknown"),
        (httpx.ReadTimeout("slow"), "unknown"),
        (httpx.ConnectError("down"), "unknown"),
    ],
)
async def test_answers_that_are_not_a_payment(
    answer: httpx.Response | httpx.HTTPError, expected_status: str
) -> None:
    result = await ScriptedProvider(answer).send()

    assert result.status == expected_status
    assert result.error


@pytest.mark.parametrize(
    ("answer", "expected_status", "expected_refund_id"),
    [
        (httpx.Response(200, json={"refunds": [REFUND]}), "paid", "r1"),
        (httpx.Response(200, json={"refunds": []}), "not_paid", None),
        (httpx.Response(500), "unknown", None),
        (httpx.Response(200, json={}), "unknown", None),
        (httpx.ReadTimeout("slow"), "unknown", None),
    ],
)
async def test_looking_up_a_refund(
    answer: httpx.Response | httpx.HTTPError, expected_status: str, expected_refund_id: str | None
) -> None:
    provider = ScriptedProvider(answer)

    result = await provider.client.find_refund("aurora", "ORD-2001")

    assert (result.status, result.refund_id) == (expected_status, expected_refund_id)
    assert dict(provider.request.url.params) == {"tenant": "aurora", "order_id": "ORD-2001"}
