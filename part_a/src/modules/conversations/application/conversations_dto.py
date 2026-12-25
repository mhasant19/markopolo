"""The data the conversation services pass on and return."""

from pydantic import BaseModel

from src.modules.conversations.domain.conversation_words import ActionOutcome, ActionType


class ActionDTO(BaseModel):
    """What a message caused, whether or not it was carried out."""

    type: ActionType
    outcome: ActionOutcome
    order_id: str | None
