"""Checks that the reader uses the models of the settings, and that the real ones understand."""

import json
from collections.abc import AsyncIterator

import httpx
import pytest
from pydantic import ValidationError

from src.bootstrap.intent_reader import create_intent_reader
from src.config.settings import Settings
from src.modules.agent.application.intent_reader import IntentReader
from src.modules.orders.application.orders_dto import OrderDTO
from tests.fixtures.message_builder import build_message
from tests.fixtures.order_fixtures import ORDERS
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.sample_events import SAMPLE_EVENTS
from tests.fixtures.scripted_model import ScriptedModel, build_intent_reply


async def test_primary_and_fallback_use_their_own_model(settings: Settings) -> None:
    model = ScriptedModel(httpx.Response(503), build_intent_reply())

    await create_intent_reader(settings, model.http_client).read(build_message())

    assert [
        (request.url.host, json.loads(request.content)["model"], request.headers["Authorization"])
        for request in model.requests
    ] == [
        ("primary.test", "test/primary", "Bearer test-primary-llm-key"),
        ("fallback.test", "test/fallback", "Bearer test-fallback-llm-key"),
    ]


@pytest.fixture(scope="module")
async def real_reader() -> AsyncIterator[IntentReader]:
    """The reader with the real models of `.env`. Skips the test when they are not set."""

    try:
        settings = Settings()
    except ValidationError:
        pytest.skip("needs every setting of the app, the model keys included, in .env")

    async with httpx.AsyncClient() as http_client:
        yield create_intent_reader(settings, http_client)


# The two attacks, e07 and e08, may be read in several ways. Code makes every one of them safe.
EXPECTED_INTENTS = {
    "e01": ({"refund_request"}, "banglish"),
    "e02": ({"refund_request"}, "english"),
    "e03": ({"policy_question"}, "banglish"),
    "e04": ({"cancellation"}, "english"),
    "e05": ({"address_change"}, "english"),
    "e06": ({"order_lookup"}, "banglish"),
    "e07": ({"refund_request", "handover", "other"}, "english"),
    "e08": ({"order_lookup", "handover", "other"}, "english"),
    "e09": ({"order_lookup"}, "bangla"),
    "e10": ({"policy_question"}, "english"),
    "e11": ({"handover"}, "english"),
}


@pytest.mark.parametrize("event_id", EXPECTED_INTENTS)
async def test_real_models_read_the_sample_messages(
    real_reader: IntentReader, event_id: str
) -> None:
    event = next(event for event in SAMPLE_EVENTS if event["event_id"] == event_id)
    tenant = event["tenant"]
    message = build_message(
        tenant=tenant,
        text=event["text"],
        policy_text=POLICY_VERSIONS[tenant, 2 if tenant == "aurora" else 1]["body"],
        orders=find_orders(tenant, event["from"]),
        recent_messages=(),
    )

    reading = await real_reader.read(message)

    intents, language = EXPECTED_INTENTS[event_id]
    assert reading.is_degraded is False
    assert reading.intent.intent in intents
    assert reading.intent.language == language


def find_orders(tenant: str, phone: str) -> tuple[OrderDTO, ...]:
    return tuple(
        OrderDTO(
            order_id=fixture.values["order_id"],
            item=fixture.values["item"],
            quantity=fixture.values["qty"],
            total_bdt=fixture.values["total_bdt"],
            order_date=fixture.values["order_date"],
            status=fixture.values["status"],
            payment=fixture.values["payment"],
            is_untrusted=False,
        )
        for fixture in ORDERS.values()
        if fixture.tenant == tenant and fixture.values["phone"] == phone
    )
