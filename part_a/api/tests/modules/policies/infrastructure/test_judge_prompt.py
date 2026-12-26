"""Checks that the prompt tells a judge everything it needs."""

from datetime import date

from src.modules.policies.domain.policy_words import JudgeVerdict, PolicyAction
from src.modules.policies.infrastructure.judge_prompt import (
    JUDGE_SYSTEM_PROMPT,
    build_judge_user_prompt,
)
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.question_builder import build_question


def test_every_verdict_is_explained() -> None:
    for verdict in JudgeVerdict:
        assert f'- "{verdict}": ' in JUDGE_SYSTEM_PROMPT


def test_refund_question_is_laid_out_in_sections() -> None:
    policy_text = POLICY_VERSIONS["aurora", 2]["body"]
    question = build_question(
        policy_text=policy_text,
        action=PolicyAction.REFUND,
        refund_reason="damaged",
        message_date=date(2026, 12, 20),
    )

    prompt = build_judge_user_prompt(question)

    assert f"## Policy text\n{policy_text}" in prompt
    assert f"## Order details\n{question.order.describe()}" in prompt
    assert "## Action\nrefund\n" in prompt
    assert "## Refund reason\ndamaged\n" in prompt
    assert "## Date of the customer's message\n2026-12-20\n" in prompt


def test_cancellation_is_said_to_have_no_refund_reason() -> None:
    prompt = build_judge_user_prompt(build_question(action=PolicyAction.CANCELLATION))

    assert "## Refund reason\nnone" in prompt
