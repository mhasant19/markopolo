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
    orders_by_tenant = read_orders(ORDERS_FILE.read_text(encoding="utf-8").splitlines())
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
