"""Checks which figures raise an alert."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from src.modules.dashboard.domain.alert_rules import BrandFigures, find_alerts

NOW = datetime(2026, 12, 21, 12, tzinfo=UTC)

# Every figure is exactly at its limit, which is still allowed.
FIGURES_AT_THEIR_LIMITS = BrandFigures(
    message_count=100,
    degraded_message_count=5,
    stuck_message_count=0,
    refund_needing_person_count=0,
    oldest_pending_approval_at=NOW - timedelta(hours=24),
    p95_wait_ms=10_000,
    average_cost_per_message_usd=Decimal("0.005"),
)


def test_figures_at_their_limits_raise_no_alert() -> None:
    assert find_alerts(FIGURES_AT_THEIR_LIMITS, NOW) == []


def test_period_without_messages_raises_no_alert() -> None:
    nothing_happened = BrandFigures(
        message_count=0,
        degraded_message_count=0,
        stuck_message_count=0,
        refund_needing_person_count=0,
        oldest_pending_approval_at=None,
        p95_wait_ms=None,
        average_cost_per_message_usd=None,
    )

    assert find_alerts(nothing_happened, NOW) == []


def test_each_figure_beyond_its_limit_raises_its_alert() -> None:
    figures_beyond_their_limits = BrandFigures(
        message_count=100,
        degraded_message_count=6,
        stuck_message_count=2,
        refund_needing_person_count=1,
        oldest_pending_approval_at=NOW - timedelta(hours=25),
        p95_wait_ms=10_001,
        average_cost_per_message_usd=Decimal("0.0051"),
    )

    alerts = find_alerts(figures_beyond_their_limits, NOW)

    assert [alert.name for alert in alerts] == [
        "stuck_messages",
        "refunds_need_person",
        "approval_waiting_long",
        "degraded_messages",
        "slow_replies",
        "cost_above_limit",
    ]
    assert alerts[0].message == "Messages without a reply for over 5 minutes: 2"
    assert alerts[3].message == "Messages that no model could read: 6 of 100"


def test_a_few_messages_say_too_little_about_the_models() -> None:
    one_bad_message_of_ten = replace(
        FIGURES_AT_THEIR_LIMITS, message_count=10, degraded_message_count=1
    )

    assert find_alerts(one_bad_message_of_ten, NOW) == []
