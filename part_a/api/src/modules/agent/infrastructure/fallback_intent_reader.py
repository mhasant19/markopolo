"""The intent reader the app uses: two models, then keyword rules."""

from decimal import Decimal

from src.config.constants import PROMPT_VERSION
from src.modules.agent.application.intent import Intent, IntentName
from src.modules.agent.application.intent_reader import (
    CustomerMessage,
    IntentReader,
    IntentReading,
)
from src.modules.agent.application.keyword_reader import detect_language, read_by_keywords
from src.modules.agent.infrastructure.model_reader import ModelReader, ModelReadingStatus
from src.shared.infrastructure.language_models.chat_client import ChatResult

_KEYWORD_READER_NAME = "keyword rules"


class FallbackIntentReader(IntentReader):
    """Asks the fallback model only when the primary is unavailable."""

    def __init__(self, primary: ModelReader, fallback: ModelReader) -> None:
        self._model_readers = (primary, fallback)

    async def read(self, message: CustomerMessage) -> IntentReading:
        calls: list[ChatResult] = []

        for model_reader in self._model_readers:
            reading = await model_reader.read(message)
            calls.extend(reading.calls)

            if reading.intent is not None:
                return _build_reading(reading.intent, reading.model_name, calls)

            # This model was reached and still could not answer, twice. The message is the
            # likely reason, so a person reads it instead of the next model.
            if reading.status == ModelReadingStatus.UNUSABLE:
                handover = Intent(
                    language=detect_language(message.text), intent=IntentName.HANDOVER
                )

                return _build_reading(handover, reading.model_name, calls, is_degraded=True)

        return _build_reading(
            read_by_keywords(message.text), _KEYWORD_READER_NAME, calls, is_degraded=True
        )


def _build_reading(
    intent: Intent, reader_name: str, calls: list[ChatResult], *, is_degraded: bool = False
) -> IntentReading:
    costs = [call.cost_usd for call in calls if call.cost_usd is not None]

    return IntentReading(
        intent=intent,
        reader_name=reader_name,
        prompt_version=None if reader_name == _KEYWORD_READER_NAME else PROMPT_VERSION,
        cost_usd=sum(costs, Decimal(0)) if len(costs) == len(calls) else None,
        latency_ms=sum(call.latency_ms for call in calls),
        is_degraded=is_degraded,
    )
