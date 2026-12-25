"""The data the conversation services pass on and return."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from src.modules.agent.application.intent import Language
from src.modules.conversations.domain.conversation_words import ActionOutcome, ActionType


@dataclass(frozen=True, kw_only=True)
class IncomingMessage:
    """One customer message, as the webhook received it."""

    event_id: str
    # In the stored format, +8801XXXXXXXXX.
    phone: str
    seq: int
    sent_at: datetime
    text: str


class ActionDTO(BaseModel):
    """What a message caused, whether or not it was carried out."""

    type: ActionType
    outcome: ActionOutcome
    order_id: str | None


class WebhookReplyDTO(BaseModel):
    """The answer to one message. It is stored with the event exactly as it is sent."""

    event_id: str
    # The text for the customer.
    reply: str
    language: Language
    # None when the message caused none.
    action: ActionDTO | None
    # A human must take over.
    handover: bool
    # The event was answered before, and this is the answer it got then.
    duplicate: bool = False
    # None when the message failed before the policy was found.
    policy_version: int | None
    # No model could say what the customer wants.
    degraded: bool


class UnfinishedEventDTO(BaseModel):
    """A message that has no reply yet."""

    model_config = ConfigDict(from_attributes=True)

    event_id: str
    phone: str
    seq: int
    sent_at: datetime
    text: str
    received_at: datetime


class HandoverDTO(BaseModel):
    """Something a person of the support team has to look at."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    event_id: str
    phone: str
    order_id: str | None
    reason: str
    created_at: datetime


class PendingWorkDTO(BaseModel):
    unfinished_events: list[UnfinishedEventDTO]
    open_handovers: list[HandoverDTO]
