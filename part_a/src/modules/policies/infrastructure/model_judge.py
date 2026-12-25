"""A policy judge that asks a language model."""

from pydantic import BaseModel, ValidationError

from src.config.constants import MODEL_ANSWER_MAX_ATTEMPTS
from src.modules.policies.domain.policy_judge import (
    JudgeAnswer,
    JudgeCall,
    JudgeResult,
    JudgeResultStatus,
    PolicyJudge,
    find_answer_problem,
)
from src.modules.policies.domain.policy_question import PolicyQuestion
from src.modules.policies.domain.policy_words import JudgeVerdict
from src.modules.policies.infrastructure.judge_prompt import (
    JUDGE_SYSTEM_PROMPT,
    build_judge_user_prompt,
)
from src.shared.infrastructure.language_models.chat_client import ChatClient
from src.shared.infrastructure.logging.application_logger import application_logger


class ModelJudge(PolicyJudge):
    """Asks one model, and only passes on an answer that rests on the policy text."""

    def __init__(self, chat_client: ChatClient) -> None:
        self._chat_client = chat_client

    async def judge(self, question: PolicyQuestion) -> JudgeResult:
        user_prompt = build_judge_user_prompt(question)
        calls: list[JudgeCall] = []

        for _ in range(MODEL_ANSWER_MAX_ATTEMPTS):
            chat_result = await self._chat_client.ask_for_json(
                system_prompt=JUDGE_SYSTEM_PROMPT, user_prompt=user_prompt
            )
            calls.append(JudgeCall(chat_result.cost_usd, chat_result.latency_ms))

            # Asking again would only keep the customer waiting. The fallback model takes over.
            if chat_result.reply_text is None:
                return self._build_result(JudgeResultStatus.UNAVAILABLE, calls)

            try:
                answer = _read_answer(chat_result.reply_text, question.policy_text)
            except _UnusableReplyError as error:
                application_logger.warning(
                    "The judge's reply cannot be used",
                    model=self._chat_client.model_name,
                    reason=str(error),
                )
                continue

            return self._build_result(JudgeResultStatus.ANSWERED, calls, answer)

        return self._build_result(JudgeResultStatus.UNUSABLE, calls)

    def _build_result(
        self, status: JudgeResultStatus, calls: list[JudgeCall], answer: JudgeAnswer | None = None
    ) -> JudgeResult:
        return JudgeResult(
            model_name=self._chat_client.model_name,
            status=status,
            answer=answer,
            calls=tuple(calls),
        )


class _JudgeReply(BaseModel):
    """The JSON the prompt asks for."""

    verdict: str
    quote: str | None = None


class _UnusableReplyError(Exception):
    """A reply came but cannot be used. Never leaves this file."""


def _read_answer(reply_text: str, policy_text: str) -> JudgeAnswer:
    try:
        reply = _JudgeReply.model_validate_json(reply_text)
    except ValidationError as error:
        raise _UnusableReplyError("the reply is not the JSON that was asked for") from error

    problem = find_answer_problem(reply.verdict, reply.quote, policy_text)

    if problem is not None:
        raise _UnusableReplyError(problem)

    return JudgeAnswer(verdict=JudgeVerdict(reply.verdict), quote=reply.quote)
