"""Checks how audit entries are written."""

from sqlalchemy import select

from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.audit.infrastructure.audit_repository import AuditRepository
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_audit_entry


def test_entries_of_one_transaction_get_different_times(
    open_tenant_session: OpenTenantSession,
) -> None:
    """One message writes several entries at once, and their order must not be lost."""

    session = open_tenant_session("aurora")
    audit_repository = AuditRepository(session)

    audit_repository.insert(build_audit_entry(decision="first"))
    audit_repository.insert(build_audit_entry(decision="second"))
    session.commit()

    times = {entry.decision: entry.occurred_at for entry in session.scalars(select(AuditEntry))}
    assert times["first"] < times["second"]
