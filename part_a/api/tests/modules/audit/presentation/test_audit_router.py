"""Checks the audit endpoint as an admin uses it."""

from datetime import datetime

from fastapi.testclient import TestClient

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.domain.audit_words import ActorType
from tests.conftest import SIGNED_IN, OpenTenantSession


async def test_recorded_decisions_are_returned(
    client: TestClient, open_tenant_session: OpenTenantSession
) -> None:
    session = await open_tenant_session("aurora")
    audit_service = AuditService(session)
    await audit_service.record_decision(
        actor_type=ActorType.RULE,
        actor_name="refund",
        decision="pending_approval",
        inputs={"reason": "damaged"},
        event_id="e01",
        order_id="ORD-2001",
        policy_version=2,
    )
    await audit_service.record_decision(
        actor_type=ActorType.HUMAN,
        actor_name="Rahim",
        decision="approved",
        inputs={"amount_bdt": 6800},
        order_id="ORD-2001",
    )
    await session.commit()

    by_order = client.get("/admin/aurora/audit", params={"order_id": "ORD-2001"}, auth=SIGNED_IN)
    by_event = client.get("/admin/aurora/audit", params={"event_id": "e01"}, auth=SIGNED_IN)

    assert by_order.status_code == 200
    first_entry, second_entry = by_order.json()

    assert (first_entry["actor_type"], first_entry["actor_name"]) == ("rule", "refund")
    assert first_entry["inputs"] == {"reason": "damaged"}
    assert first_entry["policy_version"] == 2
    assert first_entry["decision"] == "pending_approval"
    assert datetime.fromisoformat(first_entry["occurred_at"]).tzinfo is not None
    assert (second_entry["actor_name"], second_entry["decision"]) == ("Rahim", "approved")

    assert by_event.json() == [first_entry]


def test_request_without_a_filter_is_refused(client: TestClient) -> None:
    response = client.get("/admin/aurora/audit", auth=SIGNED_IN)

    assert (response.status_code, response.json()["error"]) == (422, "invalid_request")


def test_audit_needs_the_admin_password(client: TestClient) -> None:
    response = client.get("/admin/aurora/audit", params={"order_id": "ORD-2001"})

    assert response.status_code == 401
