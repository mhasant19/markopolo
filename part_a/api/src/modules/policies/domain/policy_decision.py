"""Combines the answers of two judges into what may happen."""

from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

from src.modules.policies.domain.policy_judge import JudgeAnswer, JudgeCall
from src.modules.policies.domain.policy_words import JudgeVerdict, PolicyAction, PolicyOutcome


@dataclass(frozen=True, kw_only=True)
class JudgeOpinion:
    """One of the two answers a decision rests on."""

    model_name: str
    # True when the fallback model stood in for a judge that was unavailable.
    is_fallback: bool
    # None when no usable answer came.
    answer: JudgeAnswer | None


@dataclass(frozen=True, kw_only=True)
class PolicyDecision:
    """The outcome, and everything needed to explain it later."""

    outcome: PolicyOutcome
    # Both judges found no sentence about the action.
    policy_was_silent: bool
    opinions: tuple[JudgeOpinion, JudgeOpinion]
    # Over all calls, second tries and the fallback included. None when any call did not
    # report its cost, because a partial sum would look like the real cost.
    total_cost_usd: Decimal | None
    # The time of all calls added up. Judges are asked at the same moment, so the customer
    # waits less than this.
    total_latency_ms: int


def decide(
    action: PolicyAction,
    opinions: tuple[JudgeOpinion, JudgeOpinion],
    judge_calls: Iterable[JudgeCall],
) -> PolicyDecision:
    """Combine two opinions.

    `judge_calls` are all the calls made for this decision, including those to a judge that
    the fallback then replaced.
    """

    calls = list(judge_calls)
    costs = [call.cost_usd for call in calls if call.cost_usd is not None]
    agreed_verdict = _find_agreed_verdict(opinions)

    return PolicyDecision(
        outcome=_choose_outcome(action, agreed_verdict),
        policy_was_silent=agreed_verdict == JudgeVerdict.NOT_COVERED,
        opinions=opinions,
        total_cost_usd=sum(costs, Decimal(0)) if len(costs) == len(calls) else None,
        total_latency_ms=sum(call.latency_ms for call in calls),
    )


def _find_agreed_verdict(opinions: tuple[JudgeOpinion, JudgeOpinion]) -> JudgeVerdict | None:
    """Return the verdict both gave, or None when they differ or either gave no answer."""

    first_answer, second_answer = (opinion.answer for opinion in opinions)

    if first_answer is None or second_answer is None:
        return None

    if first_answer.verdict != second_answer.verdict:
        return None

    return first_answer.verdict


def _choose_outcome(action: PolicyAction, agreed_verdict: JudgeVerdict | None) -> PolicyOutcome:
    if agreed_verdict == JudgeVerdict.ALLOWED:
        return PolicyOutcome.ALLOWED

    if agreed_verdict == JudgeVerdict.REFUSED:
        return PolicyOutcome.REFUSED

    # A brand that states no limit of its own has none, but silence never pays money out.
    if agreed_verdict == JudgeVerdict.NOT_COVERED and action != PolicyAction.REFUND:
        return PolicyOutcome.ALLOWED

    return PolicyOutcome.NEEDS_HUMAN
