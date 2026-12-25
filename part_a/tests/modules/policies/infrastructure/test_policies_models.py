"""Checks that the database keeps policy versions as they were written."""

import pytest
from sqlalchemy import delete, update
from sqlalchemy.exc import DBAPIError

from src.modules.policies.infrastructure.policies_models import Policy
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_policy


@pytest.mark.parametrize(
    "forbidden_statement",
    [update(Policy).values(body="changed"), delete(Policy)],
    ids=["update", "delete"],
)
async def test_policy_versions_cannot_be_changed(
    open_tenant_session: OpenTenantSession, tenant: str, forbidden_statement
) -> None:
    session = await open_tenant_session(tenant)
    session.add(build_policy())
    await session.commit()

    with pytest.raises(DBAPIError, match="is append-only"):
        await session.execute(forbidden_statement)
