"""Checks which entries a request asks for, and which requests are refused."""

import pytest

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.presentation.audit_controller import list_audit_entries
from src.shared.domain.errors import InvalidRequestError
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_audit_entry


@pytest.fixture
async def audit_service(open_tenant_session: OpenTenantSession) -> AuditService:
    session = await open_tenant_session("aurora")
    session.add(build_audit_entry(decision="about the order", order_id="ORD-2001"))
    session.add(build_audit_entry(decision="about the event", event_id="e01"))
    await session.commit()

    return AuditService(session)


@pytest.mark.parametrize(
    ("order_id", "event_id", "expected_decision"),
    [("ORD-2001", None, "about the order"), (None, "e01", "about the event")],
)
async def test_the_given_filter_is_used(
    audit_service: AuditService,
    order_id: str | None,
    event_id: str | None,
    expected_decision: str,
) -> None:
    entries = await list_audit_entries(audit_service, order_id, event_id)

    assert [entry.decision for entry in entries] == [expected_decision]


@pytest.mark.parametrize(
    ("order_id", "event_id"),
    [(None, None), ("ORD-2001", "e01"), ("", None)],
    ids=["neither", "both", "empty"],
)
async def test_exactly_one_filter_is_required(
    audit_service: AuditService, order_id: str | None, event_id: str | None
) -> None:
    with pytest.raises(InvalidRequestError):
        await list_audit_entries(audit_service, order_id, event_id)
