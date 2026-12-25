"""Builds the question a policy judge is asked. A test names only the values it cares about."""

from datetime import date
from typing import Any

from src.modules.policies.domain.policy_question import OrderDetails, PolicyQuestion
from src.modules.policies.domain.policy_words import PolicyAction
from tests.fixtures.policy_fixtures import POLICY_VERSIONS


def build_question(**values: Any) -> PolicyQuestion:
    """Ask about cancelling ByteKart ORD-2001, unless told otherwise."""

    defaults = {
        "policy_text": POLICY_VERSIONS["bytekart", 1]["body"],
        "action": PolicyAction.CANCELLATION,
        "order": OrderDetails(
            item="27-inch monitor",
            quantity=1,
            total_bdt=24500,
            order_date=date(2026, 12, 15),
            status="shipped",
            payment="card",
        ),
        "message_date": date(2026, 12, 20),
    }

    return PolicyQuestion(**defaults | values)
