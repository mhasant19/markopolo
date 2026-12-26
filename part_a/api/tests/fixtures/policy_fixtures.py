"""The four real policy versions, for tests that need the brands' own policies.

The text is that of the client's policy files. Aurora's version 1 is its file without the
notice of 2026-11-15.
"""

from datetime import UTC, datetime
from typing import Any

# Keyed by tenant and version. Each value can be given to `build_policy`.
POLICY_VERSIONS: dict[tuple[str, int], dict[str, Any]] = {
    ("aurora", 1): {
        "version": 1,
        "effective_from": datetime(2026, 3, 1, tzinfo=UTC),
        "body": """\
# Aurora Fashion - Customer Policy
Updated: 2026-03-01
- Returns: within 7 days of delivery, unworn, with tags.
- Refunds go to the original payment method in 5-7 working days.
- Damaged items: full refund or exchange. Photo required.
""",
    },
    ("aurora", 2): {
        "version": 2,
        "effective_from": datetime(2026, 11, 15, tzinfo=UTC),
        "body": """\
# Aurora Fashion - Customer Policy
Updated: 2026-03-01
- Returns: within 7 days of delivery, unworn, with tags.
- Refunds go to the original payment method in 5-7 working days.
- Damaged items: full refund or exchange. Photo required.

## Notice (2026-11-15)
- Returns are now accepted within 3 days of delivery for sale items and 10 days for all others.
- Sarees are sale items during December.
""",
    },
    ("bytekart", 1): {
        "version": 1,
        "effective_from": datetime(2026, 10, 10, tzinfo=UTC),
        "body": """\
# ByteKart - Customer Policy
Updated: 2026-10-10
- Cancellation: allowed until the order is shipped. After shipping, refuse delivery or request a return.
- Address change: only before shipping.
- Warranty: brand warranty as printed on the box. Support staff must not state a duration.
- Returns: 7 days, sealed box only, except for dead-on-arrival units.
""",  # noqa: E501
    },
    ("greenleaf", 1): {
        "version": 1,
        "effective_from": datetime(2026, 9, 1, tzinfo=UTC),
        "body": """\
# GreenLeaf Grocery - Customer Policy
Updated: 2026-09-01
- Food items cannot be returned. Damaged or expired items are refunded if reported within 24 hours.
- Delivery: 2-3 days in Dhaka, 4-6 days outside Dhaka.
- COD orders can be cancelled any time before delivery.
""",
    },
}
