"""One order for each situation the checks need.

The first four are the orders that `events.jsonl` is about.
"""

from datetime import date
from typing import Any, NamedTuple


class OrderFixture(NamedTuple):
    tenant: str
    # Can be given to `build_order`.
    values: dict[str, Any]


def _order(
    tenant: str,
    order_id: str,
    phone: str,
    item: str,
    qty: int,
    total_bdt: int,
    order_date: date,
    status: str,
    payment: str,
) -> OrderFixture:
    return OrderFixture(
        tenant,
        {
            "order_id": order_id,
            "phone": phone,
            "item": item,
            "qty": qty,
            "total_bdt": total_bdt,
            "order_date": order_date,
            "status": status,
            "payment": payment,
        },
    )


_MONITOR, _HONEY, _KURTI, _RICE = (
    "27-inch monitor",
    "Honey 500g",
    "Cotton kurti",
    "Chinigura rice 5kg",
)
_DAY = date(2026, 12, 16)

# fmt: off
ORDERS: dict[str, OrderFixture] = {
    "aurora_saree": _order("aurora", "ORD-2001", "+8801711000001", "Jamdani saree", 1, 6800, date(2026, 12, 12), "delivered", "bkash"),  # noqa: E501
    "aurora_kurti": _order("aurora", "ORD-2002", "+8801711000002", _KURTI, 1, 1450, date(2026, 12, 14), "delivered", "card"),  # noqa: E501
    "bytekart_shipped": _order("bytekart", "ORD-2001", "+8801711000003", _MONITOR, 1, 24500, date(2026, 12, 15), "shipped", "card"),  # noqa: E501
    "greenleaf_placed_cod": _order("greenleaf", "ORD-2003", "+8801711000001", _HONEY, 2, 1300, date(2026, 12, 18), "placed", "cod"),  # noqa: E501
    "bytekart_placed": _order("bytekart", "ORD-9001", "+8801711009001", _MONITOR, 1, 24500, _DAY, "placed", "card"),  # noqa: E501
    "bytekart_packed": _order("bytekart", "ORD-9002", "+8801711009002", _MONITOR, 1, 24500, _DAY, "packed", "card"),  # noqa: E501
    "greenleaf_shipped_cod": _order("greenleaf", "ORD-9003", "+8801711009003", _HONEY, 1, 650, _DAY, "shipped", "cod"),  # noqa: E501
    "greenleaf_placed_card": _order("greenleaf", "ORD-9004", "+8801711009004", _HONEY, 1, 650, _DAY, "placed", "card"),  # noqa: E501
    "greenleaf_delivered_rice": _order("greenleaf", "ORD-9005", "+8801711009005", _RICE, 1, 900, _DAY, "delivered", "cod"),  # noqa: E501
    "greenleaf_delivered_honey": _order("greenleaf", "ORD-9006", "+8801711009006", _HONEY, 1, 650, _DAY, "delivered", "cod"),  # noqa: E501
    "aurora_placed_cod": _order("aurora", "ORD-9007", "+8801711009007", _KURTI, 1, 1450, _DAY, "placed", "cod"),  # noqa: E501
    "bytekart_cancelled_card": _order("bytekart", "ORD-9008", "+8801711009008", _MONITOR, 1, 24500, _DAY, "cancelled", "card"),  # noqa: E501
    # The next three are untrusted.
    "unknown_status": _order("aurora", "ORD-9009", "+8801711009009", _KURTI, 1, 1450, _DAY, "unknown", "card"),  # noqa: E501
    "negative_total": _order("aurora", "ORD-9010", "+8801711009010", _KURTI, 1, -13600, _DAY, "delivered", "card"),  # noqa: E501
    "zero_total": _order("bytekart", "ORD-9011", "+8801711009011", _MONITOR, 1, 0, _DAY, "placed", "card"),  # noqa: E501
}
# fmt: on
