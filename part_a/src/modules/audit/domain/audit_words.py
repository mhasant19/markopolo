"""The fixed words used in an audit entry."""

from enum import StrEnum


class ActorType(StrEnum):
    """Who made the decision."""

    MODEL = "model"
    RULE = "rule"
    HUMAN = "human"
    SYSTEM = "system"
