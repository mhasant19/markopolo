"""Checks that the database keeps audit entries as they were written."""

import pytest
from sqlalchemy import delete, update
from sqlalchemy.exc import DBAPIError

from src.modules.audit.infrastructure.audit_models import AuditEntry
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_audit_entry


@pytest.mark.parametrize(
    "forbidden_statement",
    [update(AuditEntry).values(decision="executed"), delete(AuditEntry)],
    ids=["update", "delete"],
)
async def test_audit_entries_cannot_be_changed(
    open_tenant_session: OpenTenantSession, tenant: str, forbidden_statement
) -> None:
    session = await open_tenant_session(tenant)
    session.add(build_audit_entry())
    await session.commit()

    with pytest.raises(DBAPIError, match="is append-only"):
        await session.execute(forbidden_statement)
