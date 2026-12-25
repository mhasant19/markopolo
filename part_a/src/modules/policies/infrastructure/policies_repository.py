"""Writes to the policies table."""

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.policies.infrastructure.policies_models import Policy


class PoliciesRepository:
    """Adds versions. There is no update and no delete, and the database refuses both."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def insert(self, policy: Policy) -> None:
        self._session.add(policy)
        await self._session.flush()
