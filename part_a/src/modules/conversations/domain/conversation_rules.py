"""What code decides about a message from its position in the conversation.

No message waits for an earlier one. A message is handled when it arrives.
"""

from src.modules.conversations.domain.conversation_words import ActionType

_STATE_CHANGING_ACTIONS = frozenset(
    {ActionType.CANCELLATION, ActionType.ADDRESS_CHANGE, ActionType.REFUND_REQUEST}
)


def must_be_skipped(action: str, seq: int, next_seq: int) -> bool:
    """Return whether a request arrived too late to be carried out.

    `next_seq` is one more than the highest seq handled so far. A message below it is late,
    and a newer message may have replaced what it asks for. A late question is still answered.
    """

    return seq < next_seq and action in _STATE_CHANGING_ACTIONS


def find_next_seq(seq: int, next_seq: int) -> int:
    """Return the next expected seq after this message. A late message does not lower it."""

    return max(next_seq, seq + 1)
