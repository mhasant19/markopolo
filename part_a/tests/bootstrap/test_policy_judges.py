"""Checks that each judge uses its own model, address and key."""

import json

from src.bootstrap.policy_judges import create_policy_judges
from src.config.settings import Settings
from tests.fixtures.question_builder import build_question
from tests.fixtures.scripted_model import ScriptedModel, build_judge_reply


async def test_each_judge_calls_its_own_model(settings: Settings) -> None:
    model = ScriptedModel(*(build_judge_reply("cannot_tell", "") for _ in range(3)))
    judges = create_policy_judges(settings, model.http_client)

    for judge in (judges.judge_1, judges.judge_2, judges.fallback):
        await judge.judge(build_question())

    assert [
        (
            request.url.host,
            json.loads(request.content)["model"],
            request.headers["Authorization"],
        )
        for request in model.requests
    ] == [
        ("judge-1.test", "test/judge-1", "Bearer test-judge-1-llm-key"),
        ("judge-2.test", "test/judge-2", "Bearer test-judge-2-llm-key"),
        ("fallback.test", "test/fallback", "Bearer test-fallback-llm-key"),
    ]
