"""An intent reader for tests. It calls no model."""

import asyncio
from decimal import Decimal
from typing import Any

from src.modules.agent.application.intent import Intent
from src.modules.agent.application.intent_reader import (
    CustomerMessage,
    IntentReader,
    IntentReading,
)


class FakeIntentReader(IntentReader):
    """Gives the intent scripted for the text of a message, and records what it was shown.

    A text that is not in the script raises an error, which a real reader never does.
    """

    def __init__(self, intents_by_text: dict[str, dict[str, Any]]) -> None:
        self._intents_by_text = intents_by_text
        self.messages_read: list[CustomerMessage] = []

    async def read(self, message: CustomerMessage) -> IntentReading:
        self.messages_read.append(message)
        # Lets other requests run, as a real model call does.
        await asyncio.sleep(0.01)

        return IntentReading(
            intent=Intent.model_validate(
                {"language": "english"} | self._intents_by_text[message.text]
            ),
            reader_name="fake/reader",
            prompt_version="v1",
            cost_usd=Decimal("0.001"),
            latency_ms=10,
            is_degraded=False,
        )
