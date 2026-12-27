"""Checks the dashboard endpoint as an admin uses it."""

from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi.testclient import TestClient

from tests.conftest import SIGNED_IN, OpenTenantSession
from tests.fixtures.row_builders import build_audit_entry


async def test_dashboard_shows_what_the_models_cost_in_the_period(
    client: TestClient, open_tenant_session: OpenTenantSession
) -> None:
    session = await open_tenant_session("aurora")
    session.add_all(
        [
            build_audit_entry(event_id="e01", cost_usd=Decimal("0.0003"), latency_ms=1000),
            build_audit_entry(event_id="e02", cost_usd=Decimal("0.0001"), latency_ms=3000),
            build_audit_entry(
                event_id="e03",
                cost_usd=Decimal("0.5"),
                latency_ms=9000,
                occurred_at=datetime.now(UTC) - timedelta(hours=3),
            ),
        ]
    )
    await session.commit()

    response = client.get("/admin/aurora/dashboard", params={"hours": 2}, auth=SIGNED_IN)

    assert response.status_code == 200
    dashboard = response.json()
    assert dashboard["period_hours"] == 2
    assert dashboard["model_use"]["message_count"] == 2
    assert Decimal(dashboard["model_use"]["total_cost_usd"]) == Decimal("0.0004")
    assert Decimal(dashboard["average_cost_per_message_usd"]) == Decimal("0.0002")

    # Another brand sees none of it.
    other_brand = client.get("/admin/bytekart/dashboard", auth=SIGNED_IN).json()
    assert other_brand["model_use"]["step_count"] == 0
    assert other_brand["average_cost_per_message_usd"] is None


def test_period_must_be_at_least_one_hour(client: TestClient) -> None:
    response = client.get("/admin/aurora/dashboard", params={"hours": 0}, auth=SIGNED_IN)

    assert (response.status_code, response.json()["error"]) == (422, "invalid_request")


def test_dashboard_needs_the_admin_password(client: TestClient) -> None:
    assert client.get("/admin/aurora/dashboard").status_code == 401
