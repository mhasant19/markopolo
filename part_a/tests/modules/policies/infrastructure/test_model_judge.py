"""Checks how a judge deals with good, bad and missing replies of its model."""

import io
from decimal import Decimal

import httpx
import pytest

from src.modules.policies.domain.policy_judge import JudgeAnswer
from src.modules.policies.domain.policy_words import JudgeVerdict
from src.modules.policies.infrastructure.model_judge import ModelJudge
from tests.conftest import read_application_log_entries
from tests.fixtures.question_builder import build_question
from tests.fixtures.scripted_model import ScriptedModel, build_judge_reply, build_model_reply

QUOTE = "Cancellation: allowed until the order is shipped."


async def test_good_reply_gives_the_answer() -> None:
    model = ScriptedModel(build_judge_reply("refused", QUOTE))

    result = await ModelJudge(model.build_chat_client()).judge(build_question())

    assert result.status == "answered"
    assert result.model_name == "test/model"
    assert result.answer == JudgeAnswer(JudgeVerdict.REFUSED, QUOTE)
    assert [call.cost_usd for call in result.calls] == [Decimal("0.0001")]


@pytest.mark.parametrize("failure", [httpx.ReadTimeout("slow"), httpx.Response(500)])
async def test_unavailable_model_is_not_asked_again(
    failure: httpx.Response | httpx.HTTPError,
) -> None:
    model = ScriptedModel(failure)

    result = await ModelJudge(model.build_chat_client()).judge(build_question())

    assert result.status == "unavailable"
    assert result.answer is None
    assert len(result.calls) == len(model.requests) == 1


@pytest.mark.parametrize(
    "unusable_reply",
    [
        build_model_reply("The order cannot be cancelled."),
        build_model_reply('{"quote": "no verdict"}'),
        build_model_reply(None),
        build_judge_reply("maybe", QUOTE),
    ],
    ids=["not JSON", "no verdict", "empty", "unknown verdict"],
)
async def test_second_reply_is_used_when_the_first_cannot_be(
    unusable_reply: httpx.Response, log_output: io.StringIO
) -> None:
    model = ScriptedModel(unusable_reply, build_judge_reply("refused", QUOTE))

    result = await ModelJudge(model.build_chat_client()).judge(build_question())

    assert result.status == "answered"
    assert len(result.calls) == len(model.requests) == 2
    assert model.requests[0].content == model.requests[1].content

    [log_entry] = read_application_log_entries(log_output)
    assert log_entry["model"] == "test/model"
    assert log_entry["reason"]


@pytest.mark.parametrize(
    "build_reply",
    [
        lambda: build_model_reply("not JSON"),
        lambda: build_judge_reply("allowed", "Orders can always be cancelled."),
    ],
    ids=["not JSON", "quote not in the policy"],
)
async def test_two_unusable_replies_end_the_try(build_reply) -> None:
    model = ScriptedModel(build_reply(), build_reply())

    result = await ModelJudge(model.build_chat_client()).judge(build_question())

    assert result.status == "unusable"
    assert result.answer is None
    assert len(result.calls) == len(model.requests) == 2


async def test_model_that_goes_away_before_the_second_reply_is_unavailable() -> None:
    model = ScriptedModel(build_model_reply("not JSON"), httpx.ConnectError("gone"))

    result = await ModelJudge(model.build_chat_client()).judge(build_question())

    assert result.status == "unavailable"
    assert [call.cost_usd for call in result.calls] == [Decimal("0.0001"), None]
