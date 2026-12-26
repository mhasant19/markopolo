"""Checks which policy version is found."""

from datetime import UTC, datetime

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.policies.infrastructure.policies_query import PoliciesQuery
from tests.conftest import OpenTenantSession
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.row_builders import build_policy


@pytest.fixture
async def aurora_session(open_tenant_session: OpenTenantSession) -> AsyncSession:
    """A session on Aurora's two real versions."""

    session = await open_tenant_session("aurora")
    session.add_all(build_policy(**POLICY_VERSIONS["aurora", version]) for version in (1, 2))
    await session.commit()

    return session


@pytest.mark.parametrize(
    ("moment", "expected_version"),
    [
        (datetime(2026, 1, 1, tzinfo=UTC), None),
        (datetime(2026, 6, 1, tzinfo=UTC), 1),
        (datetime(2026, 11, 15, tzinfo=UTC), 2),
        (datetime(2026, 12, 21, tzinfo=UTC), 2),
    ],
)
async def test_version_in_force(
    aurora_session: AsyncSession, moment: datetime, expected_version: int | None
) -> None:
    policy = await PoliciesQuery(aurora_session).find_in_force(moment)

    assert (policy.version if policy else None) == expected_version


async def test_higher_version_wins_on_the_same_date(aurora_session: AsyncSession) -> None:
    second_version = POLICY_VERSIONS["aurora", 2]
    aurora_session.add(build_policy(**second_version | {"version": 3}))
    await aurora_session.commit()

    policy = await PoliciesQuery(aurora_session).find_in_force(second_version["effective_from"])

    assert policy.version == 3


async def test_find_all_returns_newest_first(aurora_session: AsyncSession) -> None:
    policies = await PoliciesQuery(aurora_session).find_all()

    assert [policy.version for policy in policies] == [2, 1]


async def test_highest_version(
    aurora_session: AsyncSession, open_tenant_session: OpenTenantSession
) -> None:
    assert await PoliciesQuery(aurora_session).find_highest_version() == 2
    assert await PoliciesQuery(await open_tenant_session("bytekart")).find_highest_version() == 0
