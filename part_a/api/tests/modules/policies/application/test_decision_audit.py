"""Checks how a policy decision is written down."""

from src.modules.policies.application.decision_audit import describe_decision, name_judges
from src.modules.policies.domain.policy_decision import PolicyDecision
from tests.fixtures.fake_policy_judge import FakePolicyCheck
from tests.fixtures.question_builder import build_question


async def decide(first: str, second: str) -> PolicyDecision:
    question = build_question()

    return await FakePolicyCheck(first, second).service.check_action(
        policy_text=question.policy_text,
        action=question.action,
        order=question.order,
        message_date=question.message_date,
    )


async def test_both_models_and_quotes_are_named() -> None:
    decision = await decide("allowed", "refused")

    assert name_judges(decision) == "model-1 + model-2, judge prompt v1"
    assert describe_decision(decision) == {
        "policy_outcome": "needs_human",
        "policy_was_silent": False,
        "judges": [
            {
                "model": "model-1",
                "is_fallback": False,
                "verdict": "allowed",
                "quote": "why model-1 says allowed",
            },
            {
                "model": "model-2",
                "is_fallback": False,
                "verdict": "refused",
                "quote": "why model-2 says refused",
            },
        ],
    }


async def test_judge_without_an_answer_has_no_verdict() -> None:
    description = describe_decision(await decide("allowed", "unusable"))

    assert description["judges"][1]["verdict"] is None
