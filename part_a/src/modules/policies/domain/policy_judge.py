"""What a judge is, what it gives back, and when its answer can be used."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum

from src.modules.policies.domain.policy_question import PolicyQuestion
from src.modules.policies.domain.policy_words import JudgeVerdict


class JudgeResultStatus(StrEnum):
    ANSWERED = "answered"
    # No reply arrived. Another model may be asked instead.
    UNAVAILABLE = "unavailable"
    # Replies arrived, but none could be used, second try included.
    UNUSABLE = "unusable"


@dataclass(frozen=True)
class JudgeAnswer:
    """A verdict with the policy sentence it rests on."""

    verdict: JudgeVerdict
    # Copied from the policy text. Always present for `allowed` and `refused`.
    quote: str | None


@dataclass(frozen=True)
class JudgeCall:
    """What one model call took. The cost is None when the provider did not report it."""

    cost_usd: Decimal | None
    latency_ms: int


@dataclass(frozen=True, kw_only=True)
class JudgeResult:
    """What came of asking one judge one question."""

    model_name: str
    status: JudgeResultStatus
    # Set only when the status is `answered`, and it has then passed `find_answer_problem`.
    answer: JudgeAnswer | None = None
    # Every call that was made, failed ones included.
    calls: tuple[JudgeCall, ...]


class PolicyJudge(ABC):
    """A model that says whether a policy allows an action."""

    @abstractmethod
    async def judge(self, question: PolicyQuestion) -> JudgeResult:
        """Answer one question. This never raises: a failure is told by the result's status."""


@dataclass(frozen=True, kw_only=True)
class PolicyJudges:
    """The judges every request shares. They are three different models."""

    judge_1: PolicyJudge
    judge_2: PolicyJudge
    # Stands in for either of the two when it is unavailable.
    fallback: PolicyJudge


def find_answer_problem(verdict: str, quote: str | None, policy_text: str) -> str | None:
    """Return why a judge's answer cannot be used, or None when it can.

    A quote that is not in the policy means the model made up what its verdict rests on.
    """

    if verdict not in list(JudgeVerdict):
        return "the verdict is not one of the allowed words"

    if verdict not in (JudgeVerdict.ALLOWED, JudgeVerdict.REFUSED):
        return None

    comparable_quote = _make_comparable(quote or "")

    if not comparable_quote:
        return "the quote is empty"

    if comparable_quote not in _make_comparable(policy_text):
        return "the quote is not in the policy text"

    return None


def _make_comparable(text: str) -> str:
    """Ignore letter case and line breaks, which models change when they copy a sentence."""

    return " ".join(text.lower().split())
