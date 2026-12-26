"""Checks an action against a brand's policy by asking two models."""

import asyncio
from datetime import date

from src.modules.policies.domain.policy_decision import JudgeOpinion, PolicyDecision, decide
from src.modules.policies.domain.policy_judge import (
    JudgeResult,
    JudgeResultStatus,
    PolicyJudges,
)
from src.modules.policies.domain.policy_question import OrderDetails, PolicyQuestion
from src.modules.policies.domain.policy_words import PolicyAction


class PolicyCheckService:
    """Asks the judges and combines what they say.

    It has no database session, so two judges asked at once can never share the one of a request.
    It holds no request data either, so all requests share one.
    """

    def __init__(self, policy_judges: PolicyJudges) -> None:
        self._policy_judges = policy_judges

    async def check_action(
        self,
        *,
        policy_text: str,
        action: PolicyAction,
        order: OrderDetails,
        message_date: date,
        refund_reason: str | None = None,
    ) -> PolicyDecision:
        """Return whether the policy allows the action.

        A model that fails never raises an error here. It makes the outcome `needs_human`.
        """

        question = PolicyQuestion(
            policy_text=policy_text,
            action=action,
            order=order,
            refund_reason=refund_reason,
            message_date=message_date,
        )

        # Asked at the same moment, so the customer waits for the slower one only.
        first, second = await asyncio.gather(
            self._policy_judges.judge_1.judge(question),
            self._policy_judges.judge_2.judge(question),
        )

        opinions = (_to_opinion(first), _to_opinion(second))
        calls = [*first.calls, *second.calls]

        # The fallback is asked only when its answer could complete a pair. One model cannot
        # give both answers, and an unusable answer has already sent the request to a human.
        if {first.status, second.status} == {
            JudgeResultStatus.UNAVAILABLE,
            JudgeResultStatus.ANSWERED,
        }:
            stand_in = await self._policy_judges.fallback.judge(question)
            stand_in_opinion = _to_opinion(stand_in, is_fallback=True)
            calls.extend(stand_in.calls)

            if first.status == JudgeResultStatus.UNAVAILABLE:
                opinions = (stand_in_opinion, opinions[1])
            else:
                opinions = (opinions[0], stand_in_opinion)

        return decide(action, opinions, calls)


def _to_opinion(result: JudgeResult, *, is_fallback: bool = False) -> JudgeOpinion:
    return JudgeOpinion(model_name=result.model_name, is_fallback=is_fallback, answer=result.answer)
