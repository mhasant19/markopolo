"""Finds the policy that applies, and adds new versions."""

from datetime import datetime

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.domain.audit_words import ActorType
from src.modules.policies.application.policies_dto import PolicyDTO
from src.modules.policies.infrastructure.policies_models import Policy
from src.modules.policies.infrastructure.policies_query import PoliciesQuery
from src.modules.policies.infrastructure.policies_repository import PoliciesRepository
from src.shared.domain.errors import InvalidRequestError, NotFoundError


class PoliciesService:
    """The versions of one brand's policy."""

    def __init__(self, session: AsyncSession, audit_service: AuditService) -> None:
        self._session = session
        self._audit_service = audit_service
        self._policies_query = PoliciesQuery(session)
        self._policies_repository = PoliciesRepository(session)

    async def get_policy_in_force(self, moment: datetime) -> PolicyDTO:
        """Return the version that applied at that moment.

        For a customer's message the moment is when it was sent, not when it is handled. A
        policy that changed in between must not change what the customer was promised.
        """

        policy = await self._policies_query.find_in_force(moment)

        if policy is None:
            raise NotFoundError(f"No policy was in force at {moment.isoformat()}")

        return PolicyDTO.model_validate(policy)

    async def list_versions(self) -> list[PolicyDTO]:
        """Return every version, the newest first."""

        return [
            PolicyDTO.model_validate(policy) for policy in await self._policies_query.find_all()
        ]

    async def add_version(
        self, *, body: str, effective_from: datetime, created_by: str
    ) -> PolicyDTO:
        """Store a new version, record who added it, and commit.

        ponytail: two people adding at the same moment pick the same number. The primary key
        refuses the second, who gets a general error and has to try again. Lock the table if
        this ever happens in practice.
        """

        if not body.strip():
            raise InvalidRequestError("The policy text must not be empty")

        policy = Policy(
            version=await self._policies_query.find_highest_version() + 1,
            effective_from=effective_from,
            body=body,
            created_by=created_by,
        )
        await self._policies_repository.insert(policy)

        await self._audit_service.record_decision(
            actor_type=ActorType.HUMAN,
            actor_name=created_by,
            decision="policy_version_added",
            inputs={"effective_from": effective_from.isoformat()},
            policy_version=policy.version,
        )
        await self._session.commit()

        return PolicyDTO.model_validate(policy)
