"""Asks one language model what a customer wants."""

from dataclasses import dataclass
from enum import StrEnum

from pydantic import ValidationError

from src.config.constants import MODEL_ANSWER_MAX_ATTEMPTS
from src.modules.agent.application.intent import Intent
from src.modules.agent.application.intent_reader import CustomerMessage
from src.modules.agent.infrastructure.intent_prompt import (
    build_intent_system_prompt,
    build_intent_user_prompt,
)
from src.shared.infrastructure.language_models.chat_client import ChatClient, ChatResult
from src.shared.infrastructure.logging.application_logger import application_logger


class ModelReadingStatus(StrEnum):
    ANSWERED = "answered"
    # No reply arrived. Another model may be asked instead.
    UNAVAILABLE = "unavailable"
    # Replies arrived, but none could be used, second try included.
    UNUSABLE = "unusable"


@dataclass(frozen=True, kw_only=True)
class ModelReading:
    """What came of asking one model about one message."""

    model_name: str
    status: ModelReadingStatus
    # Set only when the status is `answered`.
    intent: Intent | None = None
    # Every call that was made, failed ones included.
    calls: tuple[ChatResult, ...]


class ModelReader:
    def __init__(self, chat_client: ChatClient) -> None:
        self._chat_client = chat_client

    async def read(self, message: CustomerMessage) -> ModelReading:
        """Ask the model. A failure is logged and told by the status, never raised."""

        system_prompt = build_intent_system_prompt(message.tenant)
        user_prompt = build_intent_user_prompt(message)
        calls: list[ChatResult] = []

        for _ in range(MODEL_ANSWER_MAX_ATTEMPTS):
            chat_result = await self._chat_client.ask_for_json(
                system_prompt=system_prompt, user_prompt=user_prompt
            )
            calls.append(chat_result)

            # Asking again would only keep the customer waiting. The fallback model takes over.
            if chat_result.reply_text is None:
                return self._build_reading(ModelReadingStatus.UNAVAILABLE, calls)

            try:
                intent = Intent.model_validate_json(chat_result.reply_text)
            except ValidationError as error:
                # The reply itself is not logged, because it can repeat the customer's words.
                application_logger.warning(
                    "The reader's reply cannot be used",
                    model=self._chat_client.model_name,
                    wrong_fields=[".".join(map(str, item["loc"])) for item in error.errors()],
                )
                continue

            return self._build_reading(ModelReadingStatus.ANSWERED, calls, intent)

        return self._build_reading(ModelReadingStatus.UNUSABLE, calls)

    def _build_reading(
        self, status: ModelReadingStatus, calls: list[ChatResult], intent: Intent | None = None
    ) -> ModelReading:
        return ModelReading(
            model_name=self._chat_client.model_name,
            status=status,
            intent=intent,
            calls=tuple(calls),
        )
