"""Checks what is sent to a model provider, and how its replies are read."""

import asyncio
import io
import json
from collections.abc import AsyncIterator
from decimal import Decimal

import httpx
import pytest

from tests.conftest import read_application_log_entries
from tests.fixtures.scripted_model import TEST_MODEL_KEY, ScriptedModel, build_model_reply

PROMPTS = {"system_prompt": "the rules", "user_prompt": "the question"}


async def test_request_and_reply() -> None:
    model = ScriptedModel(build_model_reply('{"a": 1}', cost=0.00012))

    result = await model.build_chat_client(base_url="http://model.test/v1/").ask_for_json(**PROMPTS)

    [request] = model.requests
    assert request.url == "http://model.test/v1/chat/completions"
    assert request.headers["Authorization"] == f"Bearer {TEST_MODEL_KEY}"
    assert json.loads(request.content) == {
        "model": "test/model",
        "messages": [
            {"role": "system", "content": "the rules"},
            {"role": "user", "content": "the question"},
        ],
        "response_format": {"type": "json_object"},
    }
    assert result.reply_text == '{"a": 1}'
    assert result.cost_usd == Decimal("0.00012")
    assert result.latency_ms >= 0


async def test_a_reply_is_logged_with_its_model_and_cost(log_output: io.StringIO) -> None:
    """The eval measures each model from these lines."""

    model = ScriptedModel(build_model_reply("a secret", cost=0.00012))

    result = await model.build_chat_client().ask_for_json(**PROMPTS)

    [log_entry] = read_application_log_entries(log_output)
    assert log_entry["message"] == "The model answered"
    assert (log_entry["model"], log_entry["cost_usd"]) == ("test/model", "0.00012")
    assert log_entry["latency_ms"] == result.latency_ms
    assert "a secret" not in log_output.getvalue()


async def test_cost_that_is_not_reported_is_empty_and_zero_stays_zero() -> None:
    model = ScriptedModel(build_model_reply("a", cost=None), build_model_reply("b", cost=0))
    chat_client = model.build_chat_client()

    assert (await chat_client.ask_for_json(**PROMPTS)).cost_usd is None
    assert (await chat_client.ask_for_json(**PROMPTS)).cost_usd == 0


@pytest.mark.parametrize(
    "failure",
    [
        httpx.ReadTimeout("slow"),
        httpx.ConnectError("refused"),
        httpx.Response(500),
        httpx.Response(401, json={"error": {"message": "bad key"}}),
        httpx.Response(200, json={"error": {"code": 502, "message": "provider down"}}),
        httpx.Response(
            200, json={"choices": [{"message": {"content": "half"}, "error": {"code": 502}}]}
        ),
        httpx.Response(200, text="<html>"),
    ],
    ids=["timeout", "connection", "500", "401", "error in a 200", "broken off", "not JSON"],
)
async def test_no_reply_is_unavailable_and_logged_without_the_key(
    failure: httpx.Response | httpx.HTTPError, log_output: io.StringIO
) -> None:
    model = ScriptedModel(failure)

    result = await model.build_chat_client().ask_for_json(**PROMPTS)

    assert result.reply_text is None
    assert result.cost_usd is None

    [log_entry] = read_application_log_entries(log_output)
    assert log_entry["model"] == "test/model"
    assert log_entry["reason"]
    assert TEST_MODEL_KEY not in log_output.getvalue()


async def test_reply_that_trickles_in_is_given_up() -> None:
    async def trickle() -> AsyncIterator[bytes]:
        for _ in range(100):
            await asyncio.sleep(0.01)
            yield b" "

    model = ScriptedModel(httpx.Response(200, content=trickle()))

    result = await model.build_chat_client(timeout_seconds=0.05).ask_for_json(**PROMPTS)

    assert result.reply_text is None
    assert result.latency_ms < 500
