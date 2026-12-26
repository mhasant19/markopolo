"""Checks the cleaning on the client's real export, against what `data_analysis.md` says."""

from datetime import date

import pytest

from scripts.process_orders import ORDERS_FILE, read_orders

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
