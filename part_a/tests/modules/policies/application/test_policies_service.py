"""Checks which policy applies when, and what adding a version leaves behind."""

from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.policies.application.policies_service import PoliciesService
from src.modules.policies.infrastructure.policies_models import Policy
from src.shared.domain.errors import InvalidRequestError, NotFoundError
from tests.conftest import OpenTenantSession
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.row_builders import build_policy


@pytest.fixture
async def policies_service(open_tenant_session: OpenTenantSession) -> PoliciesService:
    """The service of ByteKart, which has its one real version."""

    session = await open_tenant_session("bytekart")
    session.add(build_policy(**POLICY_VERSIONS["bytekart", 1]))
    await session.commit()

    return PoliciesService(session, AuditService(session))


async def test_new_version_applies_from_its_own_date(policies_service: PoliciesService) -> None:
    now = datetime.now(UTC)

    added = await policies_service.add_version(
        body="# New policy", effective_from=now + timedelta(days=1), created_by="Rahim"
    )

    assert added.version == 2
    assert (await policies_service.get_policy_in_force(now)).version == 1
    assert await policies_service.get_policy_in_force(now + timedelta(days=2)) == added


async def test_no_policy_in_force_is_not_found(policies_service: PoliciesService) -> None:
    with pytest.raises(NotFoundError):
        await policies_service.get_policy_in_force(datetime(2026, 1, 1, tzinfo=UTC))


async def test_added_version_is_committed_with_its_audit_entry(
    policies_service: PoliciesService, open_tenant_session: OpenTenantSession
) -> None:
    await policies_service.add_version(
        body="# New policy",
        effective_from=datetime(2027, 1, 1, tzinfo=UTC),
        created_by="Rahim",
    )

    other_session = await open_tenant_session("bytekart")
    assert (await other_session.get(Policy, 2)).created_by == "Rahim"

    entry = (await other_session.scalars(select(AuditEntry))).one()
    assert entry.actor_type == "human"
    assert entry.actor_name == "Rahim"
    assert entry.decision == "policy_version_added"
    assert entry.policy_version == 2


@pytest.mark.parametrize("empty_text", ["", " \n\t"])
async def test_empty_text_is_refused_and_stores_nothing(
    policies_service: PoliciesService, open_tenant_session: OpenTenantSession, empty_text: str
) -> None:
    with pytest.raises(InvalidRequestError):
        await policies_service.add_version(
            body=empty_text, effective_from=datetime.now(UTC), created_by="Rahim"
        )

    session = await open_tenant_session("bytekart")
    assert await session.scalar(select(func.count()).select_from(Policy)) == 1
    assert await session.scalar(select(func.count()).select_from(AuditEntry)) == 0
