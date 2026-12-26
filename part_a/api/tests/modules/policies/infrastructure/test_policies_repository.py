"""Checks that a new policy version is stored."""

from src.modules.policies.infrastructure.policies_models import Policy
from src.modules.policies.infrastructure.policies_repository import PoliciesRepository
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_policy


async def test_insert_stores_the_version_when_the_caller_commits(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    await PoliciesRepository(session).insert(build_policy(version=3, body="# New policy"))

    assert (await (await open_tenant_session("aurora")).get(Policy, 3)) is None

    await session.commit()

    assert (await (await open_tenant_session("aurora")).get(Policy, 3)).body == "# New policy"
