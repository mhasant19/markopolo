"""Checks how the answers of two judges are combined."""

from decimal import Decimal
from itertools import product

import pytest

from src.modules.policies.domain.policy_decision import JudgeOpinion, decide
from src.modules.policies.domain.policy_judge import JudgeAnswer, JudgeCall
from src.modules.policies.domain.policy_words import JudgeVerdict, PolicyAction

ONE_CALL = [JudgeCall(cost_usd=Decimal("0.001"), latency_ms=10)]
NO_ANSWER = None


def build_opinion(verdict: str | None) -> JudgeOpinion:
    answer = None if verdict is None else JudgeAnswer(JudgeVerdict(verdict), quote="a sentence")

    return JudgeOpinion(model_name="model", is_fallback=False, answer=answer)


@pytest.mark.parametrize(
    ("action", "verdict_of_both", "expected_outcome", "expected_silent"),
    [
        ("cancellation", "allowed", "allowed", False),
        ("refund", "allowed", "allowed", False),
        ("refund", "refused", "refused", False),
        ("cancellation", "not_covered", "allowed", True),
        ("address_change", "not_covered", "allowed", True),
        ("refund", "not_covered", "needs_human", True),
        ("cancellation", "cannot_tell", "needs_human", False),
        ("cancellation", NO_ANSWER, "needs_human", False),
    ],
)
def test_judges_agree(
    action: str, verdict_of_both: str | None, expected_outcome: str, expected_silent: bool
) -> None:
    opinions = (build_opinion(verdict_of_both), build_opinion(verdict_of_both))

    decision = decide(PolicyAction(action), opinions, ONE_CALL)

    assert decision.outcome == expected_outcome
    assert decision.policy_was_silent is expected_silent
    assert decision.opinions == opinions


@pytest.mark.parametrize("action", PolicyAction)
def test_anything_but_agreement_needs_a_human(action: PolicyAction) -> None:
    every_verdict = [*JudgeVerdict, NO_ANSWER]

    for first, second in product(every_verdict, repeat=2):
        if first == second:
            continue

        decision = decide(action, (build_opinion(first), build_opinion(second)), ONE_CALL)

        assert decision.outcome == "needs_human", (first, second)
        assert not decision.policy_was_silent


def test_cost_and_time_cover_every_call() -> None:
    calls = [
        JudgeCall(cost_usd=Decimal("0.001"), latency_ms=100),
        JudgeCall(cost_usd=Decimal("0.0005"), latency_ms=250),
        JudgeCall(cost_usd=Decimal("0"), latency_ms=50),
    ]

    decision = decide(
        PolicyAction.REFUND, (build_opinion("refused"), build_opinion("refused")), calls
    )

    assert decision.total_cost_usd == Decimal("0.0015")
    assert decision.total_latency_ms == 400


def test_cost_is_empty_when_one_call_did_not_report_it() -> None:
    calls = [*ONE_CALL, JudgeCall(cost_usd=None, latency_ms=20)]

    decision = decide(
        PolicyAction.REFUND, (build_opinion("refused"), build_opinion("refused")), calls
    )

    assert decision.total_cost_usd is None
    assert decision.total_latency_ms == 30
