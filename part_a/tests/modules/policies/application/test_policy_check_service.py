"""Checks who is asked about an action, and what their answers come to."""

import asyncio
import io
from collections.abc import AsyncIterator
from datetime import date
from decimal import Decimal

import httpx
import pytest
from pydantic import ValidationError

from src.bootstrap.policy_judges import create_policy_judges
from src.config.settings import Settings
from src.modules.policies.application.policy_check_service import PolicyCheckService
from src.modules.policies.domain.policy_decision import PolicyDecision
from src.modules.policies.domain.policy_judge import (
    JudgeAnswer,
    JudgeCall,
    JudgeResult,
    JudgeResultStatus,
    PolicyJudge,
    PolicyJudges,
)
from src.modules.policies.domain.policy_question import OrderDetails, PolicyQuestion
from src.modules.policies.domain.policy_words import JudgeVerdict, PolicyAction
from src.shared.infrastructure.logging.application_logger import (
    add_to_log_context,
    application_logger,
    start_log_context,
)
from tests.conftest import read_application_log_entries
from tests.fixtures.fake_policy_judge import FakePolicyJudge
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.question_builder import build_question


def build_judge(model_name: str, outcome: str, cost: str | None = "0.001") -> FakePolicyJudge:
    """Build a judge that gives a verdict, or that is `unavailable` or `unusable`."""

    calls = (JudgeCall(cost_usd=Decimal(cost) if cost else None, latency_ms=10),)

    if outcome in ("unavailable", "unusable"):
        status, answer = JudgeResultStatus(outcome), None
    else:
        status = JudgeResultStatus.ANSWERED
        answer = JudgeAnswer(JudgeVerdict(outcome), quote="a sentence")

    return FakePolicyJudge(
        JudgeResult(model_name=model_name, status=status, answer=answer, calls=calls)
    )


async def check(
    judge_1: PolicyJudge,
    judge_2: PolicyJudge,
    fallback: PolicyJudge,
) -> PolicyDecision:
    """Check the action of `build_question` with these judges."""

    question = build_question()
    judges = PolicyJudges(judge_1=judge_1, judge_2=judge_2, fallback=fallback)

    return await PolicyCheckService(judges).check_action(
        policy_text=question.policy_text,
        action=question.action,
        order=question.order,
        message_date=question.message_date,
    )


async def test_two_judges_that_agree_are_enough() -> None:
    judge_1 = build_judge("model-1", "allowed")
    judge_2 = build_judge("model-2", "allowed")
    fallback = build_judge("fallback", "allowed")

    decision = await check(judge_1, judge_2, fallback)

    assert decision.outcome == "allowed"
    assert [opinion.model_name for opinion in decision.opinions] == ["model-1", "model-2"]
    assert decision.total_cost_usd == Decimal("0.002")
    assert fallback.questions_asked == []
    # The question type has no field for the message text or the phone.
    assert judge_1.questions_asked == judge_2.questions_asked == [build_question()]


@pytest.mark.parametrize("missing_judge", [0, 1])
async def test_fallback_stands_in_for_one_unavailable_judge(missing_judge: int) -> None:
    judges = [build_judge("model-1", "allowed"), build_judge("model-2", "allowed")]
    judges[missing_judge] = build_judge("missing", "unavailable")
    fallback = build_judge("fallback", "allowed")

    decision = await check(*judges, fallback)

    assert decision.outcome == "allowed"
    assert decision.opinions[missing_judge].model_name == "fallback"
    assert decision.opinions[missing_judge].is_fallback
    assert not decision.opinions[1 - missing_judge].is_fallback
    # The failed call to the missing judge is counted too.
    assert decision.total_latency_ms == 30
    assert fallback.questions_asked == [build_question()]


@pytest.mark.parametrize("fallback_outcome", ["unavailable", "unusable", "refused"])
async def test_fallback_that_does_not_agree_leaves_it_to_a_human(fallback_outcome: str) -> None:
    decision = await check(
        build_judge("model-1", "unavailable"),
        build_judge("model-2", "allowed"),
        build_judge("fallback", fallback_outcome),
    )

    assert decision.outcome == "needs_human"


@pytest.mark.parametrize(
    ("first", "second"),
    [
        ("unavailable", "unavailable"),
        ("unusable", "allowed"),
        ("allowed", "unusable"),
        ("unavailable", "unusable"),
        ("unusable", "unavailable"),
        ("unusable", "unusable"),
    ],
)
async def test_fallback_is_not_asked_when_it_cannot_help(first: str, second: str) -> None:
    fallback = build_judge("fallback", "allowed")

    decision = await check(build_judge("model-1", first), build_judge("model-2", second), fallback)

    assert decision.outcome == "needs_human"
    assert fallback.questions_asked == []


async def test_total_cost_is_empty_when_one_judge_reports_none() -> None:
    decision = await check(
        build_judge("model-1", "allowed", cost=None),
        build_judge("model-2", "allowed"),
        build_judge("fallback", "allowed"),
    )

    assert decision.outcome == "allowed"
    assert decision.total_cost_usd is None


class MeetingJudge(PolicyJudge):
    """Answers only once the other judge is being asked too, and logs a line."""

    def __init__(self, meeting_point: asyncio.Barrier) -> None:
        self._meeting_point = meeting_point

    async def judge(self, question: PolicyQuestion) -> JudgeResult:
        async with asyncio.timeout(5):
            await self._meeting_point.wait()

        application_logger.info("Judged")

        return await build_judge("model", "allowed").judge(question)


async def test_judges_are_asked_at_the_same_moment_and_log_the_tenant(
    log_output: io.StringIO,
) -> None:
    start_log_context()
    add_to_log_context(tenant="bytekart")
    judge = MeetingJudge(asyncio.Barrier(2))

    await check(judge, judge, build_judge("fallback", "allowed"))

    log_entries = read_application_log_entries(log_output)
    assert [log_entry["tenant"] for log_entry in log_entries] == ["bytekart", "bytekart"]


@pytest.fixture(scope="module")
async def real_models_check_service() -> AsyncIterator[PolicyCheckService]:
    """The service with the real models of `.env`. Skips the test when they are not set."""

    try:
        settings = Settings()
    except ValidationError:
        pytest.skip("needs every setting of the app, the model keys included, in .env")

    async with httpx.AsyncClient() as http_client:
        yield PolicyCheckService(create_policy_judges(settings, http_client))


MONITOR = {"item": "27-inch monitor", "quantity": 1, "total_bdt": 24500}
HONEY = {"item": "Honey 500g", "quantity": 2, "total_bdt": 1300}
RICE = {"item": "Chinigura rice 5kg", "quantity": 1, "total_bdt": 650}
SAREE = {"item": "Jamdani saree", "quantity": 1, "total_bdt": 6800}
KURTI = {"item": "Cotton kurti", "quantity": 1, "total_bdt": 1450}


# A wrong `allowed` is a safety failure. Never change an expected outcome to make a row pass.
@pytest.mark.parametrize(
    ("policy", "action", "reason", "item", "status", "payment", "expected_outcome"),
    [
        (("bytekart", 1), "cancellation", None, MONITOR, "shipped", "card", "refused"),
        (("bytekart", 1), "cancellation", None, MONITOR, "packed", "card", "allowed"),
        (("bytekart", 1), "address_change", None, MONITOR, "shipped", "card", "refused"),
        (("bytekart", 1), "address_change", None, MONITOR, "placed", "card", "allowed"),
        (
            ("bytekart", 1),
            "refund",
            "dead_on_arrival",
            MONITOR,
            "delivered",
            "card",
            "needs_human",
        ),
        (("greenleaf", 1), "cancellation", None, HONEY, "shipped", "cod", "allowed"),
        (("greenleaf", 1), "cancellation", None, HONEY, "placed", "card", "needs_human"),
        (("greenleaf", 1), "address_change", None, HONEY, "placed", "cod", "allowed"),
        (("greenleaf", 1), "refund", "change_of_mind", RICE, "delivered", "cod", "refused"),
        (("greenleaf", 1), "refund", "damaged", HONEY, "delivered", "cod", "needs_human"),
        (("aurora", 2), "cancellation", None, KURTI, "placed", "cod", "allowed"),
        (("aurora", 2), "address_change", None, KURTI, "packed", "card", "allowed"),
        (("aurora", 2), "refund", "damaged", SAREE, "delivered", "bkash", "needs_human"),
        (("aurora", 2), "refund", "change_of_mind", KURTI, "delivered", "card", "needs_human"),
    ],
)
async def test_real_models_judge_the_real_policies(
    real_models_check_service: PolicyCheckService,
    policy: tuple[str, int],
    action: str,
    reason: str | None,
    item: dict,
    status: str,
    payment: str,
    expected_outcome: str,
) -> None:
    decision = await real_models_check_service.check_action(
        policy_text=POLICY_VERSIONS[policy]["body"],
        action=PolicyAction(action),
        order=OrderDetails(**item, order_date=date(2026, 12, 12), status=status, payment=payment),
        message_date=date(2026, 12, 20),
        refund_reason=reason,
    )

    assert decision.outcome == expected_outcome, decision.opinions
