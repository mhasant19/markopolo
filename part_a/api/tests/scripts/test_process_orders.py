"""Checks the cleaning on the client's real export, against what `data_analysis.md` says."""

from datetime import date

import pytest
from sqlalchemy import Engine, func, select

from scripts.process_orders import ORDERS_FILE, count_cleaning, read_orders, store_orders
from src.config.settings import Settings
from src.modules.orders.infrastructure.orders_models import Order
from src.shared.domain.errors import UnknownTenantError
from tests.conftest import OpenTenantSession

CSV_LINES = ORDERS_FILE.read_text(encoding="utf-8").splitlines()
HEADER = CSV_LINES[0]


def test_real_export_is_cleaned() -> None:
    orders_by_tenant = read_orders(CSV_LINES)
    orders = {
        (tenant, order["order_id"]): order
        for tenant, tenant_orders in orders_by_tenant.items()
        for order in tenant_orders
    }

    # 185 rows, of which one is a copy.
    assert {tenant: len(found) for tenant, found in orders_by_tenant.items()} == {
        "aurora": 62,
        "bytekart": 61,
        "greenleaf": 61,
    }
    # 27 rows have no status, and the copy is one of them.
    assert sum(order["status"] == "unknown" for order in orders.values()) == 26
    assert orders["aurora", "ORD-1005"]["total_bdt"] == -13600
    assert [key for key, order in orders.items() if order["order_date"] is None] == [
        ("bytekart", "ORD-1010")
    ]
    assert orders["aurora", "ORD-1001"] == {
        "order_id": "ORD-1001",
        "phone": "+8801716252221",
        "item": "Denim jacket",
        "qty": 3,
        "total_bdt": 8700,
        # Written as 07/12/2026.
        "order_date": date(2026, 12, 7),
        "status": "placed",
        "payment": "card",
    }


def test_real_export_is_reported() -> None:
    assert count_cleaning(CSV_LINES) == {
        "rows in the export": 185,
        "fixed: exact copies dropped": 1,
        "fixed: phones rewritten as +8801XXXXXXXXX": 134,
        "fixed: dates rewritten as year-month-day": 107,
        "fixed: payments rewritten in small letters": 122,
        "rejected": 0,
        # 26 orders without a status, and ORD-1005 with its negative total.
        "not decided: status or total cannot be trusted": 27,
        "not decided: no real date": 1,
        "orders stored": 184,
    }


@pytest.mark.parametrize(
    "rows",
    [
        [
            "ORD-1,aurora,01711000001,Honey,1,650,2026-12-01,placed,card",
            "ORD-1,aurora,01711000001,Honey,2,650,2026-12-01,placed,card",
        ],
        ["ORD-1,aurora,01711000001,Honey,1,650,2026-12-01,lost,card"],
    ],
    ids=["same id, other values", "status nobody knows"],
)
def test_data_that_is_not_understood_is_refused(rows: list[str]) -> None:
    with pytest.raises(ValueError):
        read_orders([HEADER, *rows])


async def test_second_run_adds_nothing_and_changes_nothing(
    settings: Settings, open_tenant_session: OpenTenantSession
) -> None:
    orders_by_tenant = read_orders(CSV_LINES)

    first_counts = await store_orders(settings.database_url, orders_by_tenant)
    session = await open_tenant_session("aurora")
    (await session.get(Order, "ORD-1001")).status = "cancelled"
    await session.commit()
    second_counts = await store_orders(settings.database_url, orders_by_tenant)

    assert first_counts == {"aurora": 62, "bytekart": 61, "greenleaf": 61}
    assert second_counts == {"aurora": 0, "bytekart": 0, "greenleaf": 0}

    later_session = await open_tenant_session("aurora")
    assert await later_session.scalar(select(func.count()).select_from(Order)) == 62
    assert (await later_session.get(Order, "ORD-1001")).status == "cancelled"


async def test_unknown_brand_is_refused(settings: Settings, test_database_engine: Engine) -> None:
    with pytest.raises(UnknownTenantError):
        await store_orders(settings.database_url, {"nobrand": [{"order_id": "ORD-1"}]})
