"""The fixed words used when an action is checked against a policy."""

from enum import StrEnum


class PolicyAction(StrEnum):
    """What is checked. A return is a refund whose reason is `change_of_mind`."""

    CANCELLATION = "cancellation"
    ADDRESS_CHANGE = "address_change"
    REFUND = "refund"


class JudgeVerdict(StrEnum):
    """What one judge says about one action on one order."""

    # A sentence of the policy allows it.
    ALLOWED = "allowed"
    # A sentence of the policy forbids it.
    REFUSED = "refused"
    # The policy has no sentence at all about this action.
    NOT_COVERED = "not_covered"
    # The policy speaks about the action, but not about this case, or the answer depends on
    # something the question does not show.
    CANNOT_TELL = "cannot_tell"


class PolicyOutcome(StrEnum):
    """What the two judges together come to."""

    ALLOWED = "allowed"
    REFUSED = "refused"
    NEEDS_HUMAN = "needs_human"
