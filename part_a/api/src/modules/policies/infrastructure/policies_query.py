"""Reads from the policies table."""

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.policies.infrastructure.policies_models import Policy


class PoliciesQuery:
    """Finds the versions of the policy of the session's tenant."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def find_in_force(self, moment: datetime) -> Policy | None:
        """Return the version that applied at that moment, or None when there was none yet."""

        statement = (
            select(Policy)
            .where(Policy.effective_from <= moment)
            # Two versions can share a date. The later one was written to correct the earlier.
            .order_by(Policy.effective_from.desc(), Policy.version.desc())
            .limit(1)
        )

        return (await self._session.scalars(statement)).first()

    async def find_all(self) -> Sequence[Policy]:
        """Return every version, the newest first."""

        statement = select(Policy).order_by(Policy.version.desc())

        return (await self._session.scalars(statement)).all()

    async def find_highest_version(self) -> int:
        """Return the last version number used, or 0 when there is no version."""

        statement = select(func.coalesce(func.max(Policy.version), 0))

        return (await self._session.scalars(statement)).one()
