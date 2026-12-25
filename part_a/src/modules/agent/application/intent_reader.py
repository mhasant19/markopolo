"""What an intent reader is given, what it gives back, and the interface of one."""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal

from src.modules.agent.application.intent import Intent
from src.modules.orders.application.orders_dto import OrderDTO


@dataclass(frozen=True, kw_only=True)
class CustomerMessage:
    """One message with everything a reader may know. It holds no data of other customers."""

    tenant: str
    text: str
    policy_text: str
    orders: tuple[OrderDTO, ...]
    # The customer's last few messages before this one, the oldest first.
    recent_messages: tuple[str, ...]


@dataclass(frozen=True, kw_only=True)
class IntentReading:
    """What a reader made of a message, and what is recorded about how it did."""

    intent: Intent
    # The model that was asked last, or the name of the keyword rules.
    reader_name: str
    # None when no prompt was used.
    prompt_version: str | None
    # Over all model calls for this message. None when any call did not report its cost,
    # because a partial sum would look like the real cost.
    cost_usd: Decimal | None
    latency_ms: int
    # The intent did not come from a model, because none gave a usable answer.
    is_degraded: bool


class IntentReader(ABC):
    @abstractmethod
    async def read(self, message: CustomerMessage) -> IntentReading:
        """Read what the customer wants. This always gives an answer and never raises."""
