"""Cleans the client's order export and stores it, each order with its own brand.

    uv run python -m scripts.process_orders

The brands must exist first. Running it again adds only orders that are missing: an order that
is already stored may have been changed by a customer since, so it is left as it is.

`data_analysis.md` explains what is wrong with the export, and why each fix was chosen.
"""

import asyncio
import csv
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

from src.config.settings import DatabaseSettings
from src.modules.orders.domain.order_rules import is_untrusted_order
from src.modules.orders.domain.order_words import OrderStatus, PaymentMethod
from src.modules.orders.infrastructure.orders_repository import OrdersRepository
from src.shared.domain.phone_numbers import normalise_phone_number
from src.shared.infrastructure.persistence.database import (
    create_database_engine,
    open_tenant_session,
)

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


def count_cleaning(csv_lines: list[str]) -> dict[str, int]:
    """Count what the cleaning fixed, and what it could not decide and leaves to a human.

    No row is rejected. A value that is not understood stops the whole load instead, so
    nothing is ever left out without someone noticing.
    """

    rows = list(csv.DictReader(csv_lines))
    unique_rows = {(row["tenant"], row["order_id"]): row for row in rows}.values()
    cleaned_rows = [(row, _clean(row)) for row in unique_rows]
    orders = [order for _, order in cleaned_rows]

    return {
        "rows in the export": len(rows),
        "fixed: exact copies dropped": len(rows) - len(unique_rows),
        "fixed: phones rewritten as +8801XXXXXXXXX": sum(
            order["phone"] != row["phone"] for row, order in cleaned_rows
        ),
        "fixed: dates rewritten as year-month-day": sum(
            order["order_date"] is not None and str(order["order_date"]) != row["order_date"]
            for row, order in cleaned_rows
        ),
        "fixed: payments rewritten in small letters": sum(
            order["payment"] != row["payment"] for row, order in cleaned_rows
        ),
        "rejected": 0,
        "not decided: status or total cannot be trusted": sum(
            is_untrusted_order(order["status"], order["total_bdt"]) for order in orders
        ),
        "not decided: no real date": sum(order["order_date"] is None for order in orders),
        "orders stored": len(orders),
    }


async def store_orders(
    database_url: str, orders_by_tenant: dict[str, list[dict[str, Any]]]
) -> dict[str, int]:
    """Store the orders that are missing, and return how many were added for each brand."""

    engine = create_database_engine(database_url)
    added_counts = {}

    try:
        for tenant, orders in orders_by_tenant.items():
            async with await open_tenant_session(engine, tenant) as session:
                added_counts[tenant] = await OrdersRepository(session).insert_missing(orders)
                await session.commit()
    finally:
        await engine.dispose()

    return added_counts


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


def main() -> None:
    csv_lines = ORDERS_FILE.read_text(encoding="utf-8").splitlines()
    orders_by_tenant = read_orders(csv_lines)

    for what, count in count_cleaning(csv_lines).items():
        print(f"{what}: {count}")

    added_counts = asyncio.run(store_orders(DatabaseSettings().database_url, orders_by_tenant))

    for tenant, orders in orders_by_tenant.items():
        added_count = added_counts[tenant]
        print(f"{tenant}: added {added_count}, already stored {len(orders) - added_count}")

        # Named, so that a new way of writing dates in a later export is noticed.
        for order in orders:
            if order["order_date"] is None:
                print(f"  {order['order_id']} has no real date")


if __name__ == "__main__":
    main()
