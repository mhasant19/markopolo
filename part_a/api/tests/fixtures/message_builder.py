"""Builds messages as an intent reader gets them."""

from datetime import date
from typing import Any

from src.modules.agent.application.intent_reader import CustomerMessage
from src.modules.orders.application.orders_dto import OrderDTO


def build_order_dto(**values: Any) -> OrderDTO:
    defaults = {
        "order_id": "ORD-2001",
        "item": "Jamdani saree",
        "quantity": 1,
        "total_bdt": 6800,
        "order_date": date(2026, 12, 12),
        "status": "delivered",
        "payment": "bkash",
        "is_untrusted": False,
    }

    return OrderDTO(**(defaults | values))


def build_message(**values: Any) -> CustomerMessage:
    defaults = {
        "tenant": "aurora",
        "text": "Where is it?",
        "policy_text": "- Returns: within 7 days.",
        "orders": (build_order_dto(),),
        "recent_messages": ("Hello",),
    }

    return CustomerMessage(**(defaults | values))
