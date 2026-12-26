"""Cleans the client's order export, and sorts the orders by brand.

`data_analysis.md` explains what is wrong with the export, and why each fix was chosen.
"""

import csv
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

from src.modules.orders.domain.order_words import OrderStatus, PaymentMethod
from src.shared.domain.phone_numbers import normalise_phone_number

ORDERS_FILE = Path(__file__).parents[3] / "task" / "data" / "orders.csv"

# A date with slashes is day-first.
_DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d %b %Y")


def read_orders(csv_lines: list[str]) -> dict[str, list[dict[str, Any]]]:
    """Return the cleaned orders of each brand. Raises an error on data that is not understood."""

    rows: dict[tuple[str, str], dict[str, str]] = {}

    for row in csv.DictReader(csv_lines):
        key = (row["tenant"], row["order_id"])

        # An exact copy is dropped. Of two that differ, nobody knows which one is right.
        if rows.setdefault(key, row) != row:
            raise ValueError(f"{' '.join(key)} appears twice with different values")

    orders_by_tenant = defaultdict(list)

    for (tenant, _), row in rows.items():
        orders_by_tenant[tenant].append(_clean(row))

    return dict(orders_by_tenant)


def _clean(row: dict[str, str]) -> dict[str, Any]:
    return {
        "order_id": row["order_id"],
        "phone": normalise_phone_number(row["phone"]),
        "item": row["item"],
        "qty": int(row["qty"]),
        # Kept even when it is negative. The app sends such an order to a human.
        "total_bdt": int(row["total_bdt"]),
        "order_date": _read_date(row["order_date"]),
        "status": OrderStatus(row["status"] or OrderStatus.UNKNOWN),
        "payment": PaymentMethod(row["payment"].lower()),
    }


def _read_date(text: str) -> date | None:
    """Return the date, or None for one that does not exist, such as 31/11/2026."""

    for date_format in _DATE_FORMATS:
        try:
            return datetime.strptime(text, date_format).date()
        except ValueError:
            continue

    return None
