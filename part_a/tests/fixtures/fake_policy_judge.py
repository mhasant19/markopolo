"""A judge for tests. It calls no model."""

from src.modules.policies.domain.policy_judge import JudgeResult, PolicyJudge
from src.modules.policies.domain.policy_question import PolicyQuestion


class FakePolicyJudge(PolicyJudge):
    """Always gives the result it was made with, and records what it was asked."""

    def __init__(self, scripted_result: JudgeResult) -> None:
        self._scripted_result = scripted_result
        self.questions_asked: list[PolicyQuestion] = []

    async def judge(self, question: PolicyQuestion) -> JudgeResult:
        self.questions_asked.append(question)

        return self._scripted_result
