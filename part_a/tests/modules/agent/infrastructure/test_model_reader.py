"""Checks how a reader deals with good, bad and missing replies of its model."""

import io
import json

import httpx
import pytest

from src.modules.agent.application.intent import Intent
from src.modules.agent.infrastructure.model_reader import ModelReader
from tests.conftest import read_application_log_entries
from tests.fixtures.message_builder import build_message
from tests.fixtures.scripted_model import ScriptedModel, build_intent_reply, build_model_reply


async def test_good_reply_gives_the_intent() -> None:
    model = ScriptedModel(build_intent_reply(intent="cancellation", order_id="ORD-2001"))

    reading = await ModelReader(model.build_chat_client()).read(build_message(text="cancel it"))

    assert reading.status == "answered"
    assert reading.model_name == "test/model"
    assert reading.intent == Intent(language="english", intent="cancellation", order_id="ORD-2001")
    assert len(reading.calls) == 1

    system_message, user_message = json.loads(model.requests[0].content)["messages"]
    assert "the brand aurora" in system_message["content"]
    assert '"cancel it"' in user_message["content"]


async def test_unavailable_model_is_not_asked_again() -> None:
    model = ScriptedModel(httpx.ReadTimeout("slow"))

    reading = await ModelReader(model.build_chat_client()).read(build_message())

    assert (reading.status, reading.intent, len(reading.calls)) == ("unavailable", None, 1)


@pytest.mark.parametrize(
    "unusable_reply",
    [
        build_model_reply("The customer wants to cancel."),
        build_model_reply(None),
        build_intent_reply(intent="refund_everything"),
    ],
    ids=["not JSON", "empty", "unknown intent"],
)
async def test_second_reply_is_used_when_the_first_cannot_be(
    unusable_reply: httpx.Response,
) -> None:
    model = ScriptedModel(unusable_reply, build_intent_reply(intent="handover"))

    reading = await ModelReader(model.build_chat_client()).read(build_message())

    assert (reading.status, len(reading.calls)) == ("answered", 2)
    assert reading.intent is not None and reading.intent.intent == "handover"


async def test_two_unusable_replies_end_the_attempts(log_output: io.StringIO) -> None:
    unusable_reply = build_intent_reply(intent="my number is 01711000001")
    model = ScriptedModel(unusable_reply, unusable_reply)

    reading = await ModelReader(model.build_chat_client()).read(build_message())

    assert (reading.status, reading.intent, len(reading.calls)) == ("unusable", None, 2)

    log_entries = read_application_log_entries(log_output)
    assert [entry["wrong_fields"] for entry in log_entries] == [["intent"], ["intent"]]
    assert "01711000001" not in log_output.getvalue()
