"""Checks which reader answers when models fail."""

from decimal import Decimal

import httpx

from src.modules.agent.infrastructure.fallback_intent_reader import FallbackIntentReader
from src.modules.agent.infrastructure.model_reader import ModelReader
from tests.fixtures.message_builder import build_message
from tests.fixtures.scripted_model import ScriptedModel, build_intent_reply, build_model_reply

UNAVAILABLE = httpx.Response(503)
UNUSABLE = build_model_reply("not JSON")


def build_reader(primary: ScriptedModel, fallback: ScriptedModel) -> FallbackIntentReader:
    return FallbackIntentReader(
        primary=ModelReader(primary.build_chat_client(model_name="test/primary")),
        fallback=ModelReader(fallback.build_chat_client(model_name="test/fallback")),
    )


async def test_primary_answers() -> None:
    fallback = ScriptedModel()
    reader = build_reader(ScriptedModel(build_intent_reply(intent="cancellation")), fallback)

    reading = await reader.read(build_message())

    assert (reading.intent.intent, reading.reader_name) == ("cancellation", "test/primary")
    assert (reading.prompt_version, reading.is_degraded) == ("v1", False)
    assert reading.cost_usd == Decimal("0.0001")
    assert fallback.requests == []


async def test_second_try_of_the_primary_is_used_before_the_fallback() -> None:
    fallback = ScriptedModel()
    reader = build_reader(
        ScriptedModel(UNUSABLE, build_intent_reply(intent="cancellation")), fallback
    )

    reading = await reader.read(build_message())

    assert (reading.intent.intent, reading.is_degraded) == ("cancellation", False)
    assert reading.cost_usd == Decimal("0.0002")
    assert fallback.requests == []


async def test_fallback_answers_when_the_primary_is_unavailable() -> None:
    reader = build_reader(
        ScriptedModel(UNAVAILABLE), ScriptedModel(build_intent_reply(intent="cancellation"))
    )

    reading = await reader.read(build_message())

    assert (reading.intent.intent, reading.reader_name) == ("cancellation", "test/fallback")
    assert reading.is_degraded is False
    # The provider of the primary did not say what the failed call cost.
    assert reading.cost_usd is None


async def test_unusable_primary_goes_to_a_human() -> None:
    fallback = ScriptedModel()
    reader = build_reader(ScriptedModel(UNUSABLE, UNUSABLE), fallback)

    # The keyword rules would call this an order lookup.
    reading = await reader.read(build_message(text="ORD-2001 er status ki?"))

    assert (reading.intent.intent, reading.intent.language) == ("handover", "banglish")
    assert reading.is_degraded is True
    assert fallback.requests == []


async def test_keyword_rules_answer_when_both_models_are_unavailable() -> None:
    reader = build_reader(ScriptedModel(UNAVAILABLE), ScriptedModel(UNAVAILABLE))

    reading = await reader.read(build_message(text="ORD-2001 er status ki?"))

    assert (reading.intent.intent, reading.intent.order_id) == ("order_lookup", "ORD-2001")
    assert (reading.reader_name, reading.prompt_version) == ("keyword rules", None)
    assert reading.is_degraded is True
