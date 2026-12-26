"""Checks what a recorded decision holds, and that it belongs to the caller's transaction."""

from decimal import Decimal

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.domain.audit_words import ActorType
from tests.conftest import OpenTenantSession


async def test_recorded_decision_keeps_every_value(open_tenant_session: OpenTenantSession) -> None:
    audit_service = AuditService(await open_tenant_session("aurora"))

    await audit_service.record_decision(
        actor_type=ActorType.MODEL,
        actor_name="test/primary v1",
        decision="pending_approval",
        inputs={"message": "শাড়ি ছেঁড়া"},
        event_id="e01",
        order_id="ORD-2001",
        policy_version=2,
        cost_usd=Decimal("0.000123"),
        latency_ms=850,
    )

    [entry] = await audit_service.list_order_entries("ORD-2001")
    assert await audit_service.list_event_entries("e01") == [entry]

    assert entry.occurred_at.tzinfo is not None
    assert entry.model_dump(exclude={"id", "occurred_at"}) == {
        "actor_type": ActorType.MODEL,
        "actor_name": "test/primary v1",
        "decision": "pending_approval",
        "inputs": {"message": "শাড়ি ছেঁড়া"},
        "event_id": "e01",
        "order_id": "ORD-2001",
        "policy_version": 2,
        "cost_usd": Decimal("0.000123"),
        "latency_ms": 850,
    }


async def test_entry_is_lost_when_the_caller_rolls_back(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    audit_service = AuditService(session)

    await audit_service.record_decision(
        actor_type=ActorType.RULE,
        actor_name="refund",
        decision="refused",
        inputs={},
        order_id="ORD-2001",
    )
    await session.rollback()

    assert await audit_service.list_order_entries("ORD-2001") == []
