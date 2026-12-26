"""The fixed words used to describe a refund."""

from enum import StrEnum


class RefundReason(StrEnum):
    DAMAGED = "damaged"
    EXPIRED = "expired"
    DEAD_ON_ARRIVAL = "dead_on_arrival"
    CHANGE_OF_MIND = "change_of_mind"
    OTHER = "other"


class RefundStatus(StrEnum):
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    # Payment has been asked for, or is about to be. The money may already have moved.
    SENDING = "sending"
    SUCCEEDED = "succeeded"
    REJECTED = "rejected"
    NEEDS_HUMAN = "needs_human"


class RefundRequestOutcome(StrEnum):
    """What came of a customer's request for a refund."""

    PENDING_APPROVAL = "pending_approval"
    AUTO_APPROVED = "auto_approved"
    ALREADY_REQUESTED = "already_requested"
    REFUSED = "refused"
    NEEDS_HUMAN = "needs_human"
    # The customer has no such order. It may exist and belong to someone else.
    NOT_FOUND = "not_found"


class RefusalReason(StrEnum):
    # The customer has not received the item, or has not paid for it.
    NOT_DELIVERED = "not delivered"
    POLICY = "policy"
