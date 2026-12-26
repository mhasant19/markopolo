"""Judges for tests. They call no model."""

from decimal import Decimal

from src.modules.policies.application.policy_check_service import PolicyCheckService
from src.modules.policies.domain.policy_judge import (
    JudgeAnswer,
    JudgeCall,
    JudgeResult,
    JudgeResultStatus,
    PolicyJudge,
    PolicyJudges,
)
from src.modules.policies.domain.policy_question import PolicyQuestion
from src.modules.policies.domain.policy_words import JudgeVerdict


class FakePolicyJudge(PolicyJudge):
    """Always gives the result it was made with, and records what it was asked."""

    def __init__(self, scripted_result: JudgeResult) -> None:
        self._scripted_result = scripted_result
        self.questions_asked: list[PolicyQuestion] = []

    async def judge(self, question: PolicyQuestion) -> JudgeResult:
        self.questions_asked.append(question)

        return self._scripted_result


def build_judge(model_name: str, outcome: str, cost: str | None = "0.001") -> FakePolicyJudge:
    """Build a judge that gives a verdict, or that is `unavailable` or `unusable`."""

    calls = (JudgeCall(cost_usd=Decimal(cost) if cost else None, latency_ms=10),)

    if outcome in ("unavailable", "unusable"):
        status, answer = JudgeResultStatus(outcome), None
    else:
        status = JudgeResultStatus.ANSWERED
        answer = JudgeAnswer(JudgeVerdict(outcome), quote=f"why {model_name} says {outcome}")

    return FakePolicyJudge(
        JudgeResult(model_name=model_name, status=status, answer=answer, calls=calls)
    )


class FakePolicyCheck:
    """A real policy check on two fake judges. `was_asked` tells whether they were used."""

    def __init__(self, first: str, second: str | None = None) -> None:
        self.judge_1 = build_judge("model-1", first)
        self.judge_2 = build_judge("model-2", second or first)
        self.service = PolicyCheckService(
            PolicyJudges(
                judge_1=self.judge_1,
                judge_2=self.judge_2,
                fallback=build_judge("fallback", "unavailable"),
            )
        )

    @property
    def was_asked(self) -> bool:
        return bool(self.judge_1.questions_asked)
