"""Checks that a handover is closed once, and that the audit keeps who closed it."""

from uuid import uuid4

import pytest
from sqlalchemy import select

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.conversations.application.pending_work_service import PendingWorkService
from src.modules.conversations.infrastructure.conversations_models import Handover
from src.shared.domain.errors import ConflictError, NotFoundError
from tests.conftest import OpenTenantSession


async def test_closed_handover_leaves_the_list_and_is_audited(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    handover = Handover(event_id="e01", phone="+8801711000001", reason="asked", order_id="ORD-2001")
    session.add(handover)
    await session.commit()
    pending_work_service = PendingWorkService(session, AuditService(session))

    await pending_work_service.close_handover(handover.id, "Rahim")

    assert (await pending_work_service.list_pending()).open_handovers == []

    # Another session sees it, so the closing and its audit entry were committed.
    [entry] = await (await open_tenant_session("aurora")).scalars(select(AuditEntry))
    assert (entry.actor_type, entry.actor_name, entry.decision) == (
        "human",
        "Rahim",
        "handover_closed",
    )
    assert (entry.event_id, entry.order_id) == ("e01", "ORD-2001")
    assert entry.inputs == {"handover_id": str(handover.id), "reason": "asked"}


async def test_handover_cannot_be_closed_twice_or_when_unknown(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    handover = Handover(event_id="e01", phone="+8801711000001", reason="asked")
    session.add(handover)
    await session.commit()
    pending_work_service = PendingWorkService(session, AuditService(session))

    await pending_work_service.close_handover(handover.id, "Rahim")

    with pytest.raises(ConflictError):
        await pending_work_service.close_handover(handover.id, "Karim")

    with pytest.raises(NotFoundError):
        await pending_work_service.close_handover(uuid4(), "Karim")

    entries = (await session.scalars(select(AuditEntry))).all()
    assert [entry.actor_name for entry in entries] == ["Rahim"]
