"""The fixed words used to describe messages, the actions they cause, and handovers."""

from enum import StrEnum


class EventStatus(StrEnum):
    # Stored but not answered yet. A crash can leave an event here.
    RECEIVED = "received"
    DONE = "done"


class ActionType(StrEnum):
    ORDER_LOOKUP = "order_lookup"
    CANCELLATION = "cancellation"
    ADDRESS_CHANGE = "address_change"
    REFUND_REQUEST = "refund_request"
    HANDOVER = "handover"


class ActionOutcome(StrEnum):
    EXECUTED = "executed"
    REFUSED = "refused"
    NEEDS_HUMAN = "needs_human"
    NOT_FOUND = "not_found"
    ALREADY_DONE = "already_done"

    # Refund requests only.
    PENDING_APPROVAL = "pending_approval"
    AUTO_APPROVED = "auto_approved"
    ALREADY_REQUESTED = "already_requested"

    # The message arrived after a newer one, so its change was not carried out.
    SKIPPED_LATE = "skipped_late"
    # A handover to a human was opened.
    OPENED = "opened"


class HandoverStatus(StrEnum):
    OPEN = "open"
    CLOSED = "closed"


# How the reason of a handover starts when an error stopped the message. The dashboard counts
# the failed messages by it.
FAILED_MESSAGE_REASON_PREFIX = "the message failed with"
