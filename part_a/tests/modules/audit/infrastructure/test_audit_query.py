"""Checks which audit entries are found, and in which order."""

from datetime import UTC, datetime

import pytest
from sqlalchemy.orm import Session

from src.modules.audit.infrastructure.audit_query import AuditQuery
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_audit_entry


@pytest.fixture
def aurora_session(open_tenant_session: OpenTenantSession) -> Session:
    """A session on three stored entries, the newest inserted first."""

    session = open_tenant_session("aurora")
    session.add_all(
        [
            build_audit_entry(
                decision="newer",
                order_id="ORD-2001",
                event_id="e02",
                occurred_at=datetime(2026, 12, 21, tzinfo=UTC),
            ),
            build_audit_entry(
                decision="older",
                order_id="ORD-2001",
                event_id="e01",
                occurred_at=datetime(2026, 12, 20, tzinfo=UTC),
            ),
            build_audit_entry(
                decision="other order",
                order_id="ORD-2002",
                event_id="e01",
                occurred_at=datetime(2026, 12, 22, tzinfo=UTC),
            ),
        ]
    )
    session.commit()

    return session


def test_find_by_order_returns_oldest_first(aurora_session: Session) -> None:
    entries = AuditQuery(aurora_session).find_by_order("ORD-2001")

    assert [entry.decision for entry in entries] == ["older", "newer"]


def test_find_by_event_returns_oldest_first(aurora_session: Session) -> None:
    entries = AuditQuery(aurora_session).find_by_event("e01")

    assert [entry.decision for entry in entries] == ["older", "other order"]


@pytest.mark.usefixtures("aurora_session")
def test_another_tenant_finds_nothing(open_tenant_session: OpenTenantSession) -> None:
    assert AuditQuery(open_tenant_session("bytekart")).find_by_order("ORD-2001") == []
