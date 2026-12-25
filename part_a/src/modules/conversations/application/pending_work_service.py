"""Reports what is still open in the conversations of one brand."""

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.conversations.application.conversations_dto import (
    HandoverDTO,
    PendingWorkDTO,
    UnfinishedEventDTO,
)
from src.modules.conversations.infrastructure.conversations_query import ConversationsQuery


class PendingWorkService:
    def __init__(self, session: AsyncSession) -> None:
        self._conversations_query = ConversationsQuery(session)

    async def list_pending(self) -> PendingWorkDTO:
        """Return the messages without a reply and the open handovers, the oldest first.

        After a restart, this and the list of unfinished refunds show everything pending.
        """

        events = await self._conversations_query.find_unfinished_events()
        handovers = await self._conversations_query.find_open_handovers()

        return PendingWorkDTO(
            unfinished_events=[UnfinishedEventDTO.model_validate(event) for event in events],
            open_handovers=[HandoverDTO.model_validate(handover) for handover in handovers],
        )
