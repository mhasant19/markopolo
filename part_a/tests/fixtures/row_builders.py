"""Builds valid rows for tests. A test names only the values it cares about."""

from datetime import UTC, date, datetime
from typing import Any

from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.conversations.infrastructure.conversations_models import Event
from src.modules.orders.infrastructure.orders_models import Order
from src.modules.policies.infrastructure.policies_models import Policy
from src.modules.refunds.infrastructure.refunds_models import Refund


def build_order(**values: Any) -> Order:
    defaults = {
        "order_id": "ORD-2001",
        "phone": "+8801711000001",
        "item": "Jamdani saree",
        "item_type": "saree",
        "qty": 1,
        "total_bdt": 6800,
        "order_date": date(2026, 12, 12),
        "status": "delivered",
        "payment": "bkash",
    }

    return Order(**defaults | values)


def build_event(**values: Any) -> Event:
    defaults = {
        "event_id": "e01",
        "phone": "+8801711000001",
        "seq": 1,
        "sent_at": datetime(2026, 12, 20, tzinfo=UTC),
        "text": "hello",
        "status": "received",
    }

    return Event(**defaults | values)


def build_refund(**values: Any) -> Refund:
    """Build a refund for the order that `build_order` makes, which must be stored first."""

    defaults = {
        "order_id": "ORD-2001",
        "amount_bdt": 6800,
        "reason": "damaged",
        "status": "pending_approval",
        "idempotency_key": "refund:aurora:ORD-2001",
        "event_id": "e01",
        "policy_version": 2,
    }

    return Refund(**defaults | values)


def build_audit_entry(**values: Any) -> AuditEntry:
    defaults = {
        "actor_type": "rule",
        "actor_name": "refund",
        "inputs": {},
        "decision": "refused",
    }

    return AuditEntry(**defaults | values)


def build_policy(**values: Any) -> Policy:
    defaults = {
        "version": 1,
        "effective_from": datetime(2026, 3, 1, tzinfo=UTC),
        "body": "# Policy",
        "rules": {},
        "created_by": "test",
    }

    return Policy(**defaults | values)
