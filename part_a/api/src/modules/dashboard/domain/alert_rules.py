"""Decides which figures of a brand need someone's attention."""

from dataclasses import dataclass
from datetime import datetime, timedelta
from decimal import Decimal
from enum import StrEnum

from src.config.constants import (
    ALERT_APPROVAL_WAIT_HOURS,
    ALERT_DEGRADED_MESSAGE_SHARE,
    ALERT_DEGRADED_SHARE_MIN_MESSAGES,
    ALERT_P95_WAIT_MS,
    MAX_AVERAGE_COST_PER_MESSAGE_USD,
    MESSAGE_STUCK_AFTER_SECONDS,
)


class AlertName(StrEnum):
    STUCK_MESSAGES = "stuck_messages"
    REFUNDS_NEED_PERSON = "refunds_need_person"
    APPROVAL_WAITING_LONG = "approval_waiting_long"
    DEGRADED_MESSAGES = "degraded_messages"
    SLOW_REPLIES = "slow_replies"
    COST_ABOVE_LIMIT = "cost_above_limit"


@dataclass(frozen=True)
class Alert:
    name: AlertName
    # For the person who reads the dashboard.
    message: str


@dataclass(frozen=True, kw_only=True)
class BrandFigures:
    """The figures the alert rules look at. None means the period has nothing to measure."""

    message_count: int
    degraded_message_count: int
    stuck_message_count: int
    refund_needing_person_count: int
    oldest_pending_approval_at: datetime | None
    p95_wait_ms: int | None
    average_cost_per_message_usd: Decimal | None


def find_alerts(figures: BrandFigures, now: datetime) -> list[Alert]:
    """Return an alert for each figure beyond its limit.

    The alerts about customers and money that wait for a person come first.
    """

    checks = [
        (
            AlertName.STUCK_MESSAGES,
            figures.stuck_message_count > 0,
            f"Messages without a reply for over {MESSAGE_STUCK_AFTER_SECONDS // 60} minutes: "
            f"{figures.stuck_message_count}",
        ),
        (
            AlertName.REFUNDS_NEED_PERSON,
            figures.refund_needing_person_count > 0,
            f"Refunds that could not be paid: {figures.refund_needing_person_count}",
        ),
        (
            AlertName.APPROVAL_WAITING_LONG,
            _has_waited_too_long(figures.oldest_pending_approval_at, now),
            f"A refund has waited for approval for over {ALERT_APPROVAL_WAIT_HOURS} hours",
        ),
        (
            AlertName.DEGRADED_MESSAGES,
            _has_too_many_degraded_messages(figures),
            f"Messages that no model could read: {figures.degraded_message_count} of "
            f"{figures.message_count}",
        ),
        (
            AlertName.SLOW_REPLIES,
            figures.p95_wait_ms is not None and figures.p95_wait_ms > ALERT_P95_WAIT_MS,
            f"1 reply in 20 took over {ALERT_P95_WAIT_MS // 1000} seconds",
        ),
        (
            AlertName.COST_ABOVE_LIMIT,
            figures.average_cost_per_message_usd is not None
            and figures.average_cost_per_message_usd > MAX_AVERAGE_COST_PER_MESSAGE_USD,
            f"The average cost of a message is above USD {MAX_AVERAGE_COST_PER_MESSAGE_USD}",
        ),
    ]

    return [Alert(name, message) for name, is_beyond_limit, message in checks if is_beyond_limit]


def _has_waited_too_long(oldest_pending_approval_at: datetime | None, now: datetime) -> bool:
    if oldest_pending_approval_at is None:
        return False

    return now - oldest_pending_approval_at > timedelta(hours=ALERT_APPROVAL_WAIT_HOURS)


def _has_too_many_degraded_messages(figures: BrandFigures) -> bool:
    if figures.message_count < ALERT_DEGRADED_SHARE_MIN_MESSAGES:
        return False

    return figures.degraded_message_count > ALERT_DEGRADED_MESSAGE_SHARE * figures.message_count
