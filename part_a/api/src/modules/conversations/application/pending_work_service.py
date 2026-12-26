"""Reports what is still open in the conversations of one brand, and closes handovers."""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.domain.audit_words import ActorType
from src.modules.conversations.application.conversations_dto import (
    HandoverDTO,
    PendingWorkDTO,
    UnfinishedEventDTO,
)
from src.modules.conversations.infrastructure.conversations_query import ConversationsQuery
from src.modules.conversations.infrastructure.conversations_repository import (
    ConversationsRepository,
)
from src.shared.domain.errors import ConflictError, NotFoundError


class PendingWorkService:
    def __init__(self, session: AsyncSession, audit_service: AuditService) -> None:
        self._session = session
        self._audit_service = audit_service
        self._conversations_query = ConversationsQuery(session)
        self._conversations_repository = ConversationsRepository(session)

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

    async def close_handover(self, handover_id: UUID, closed_by: str) -> None:
        """Take a handover off the list once a person has dealt with it, and commit.

        The audit keeps who closed it. When two people close it at once, the database lets
        one update through, and the other person is told that it was already closed.
        """

        handover = await self._conversations_query.find_handover(handover_id)

        if handover is None:
            raise NotFoundError("There is no such handover")

        was_closed = await self._conversations_repository.close_handover(
            handover_id, datetime.now(UTC)
        )

        if not was_closed:
            raise ConflictError("This handover was already closed")

        await self._audit_service.record_decision(
            actor_type=ActorType.HUMAN,
            actor_name=closed_by,
            decision="handover_closed",
            inputs={"handover_id": str(handover_id), "reason": handover.reason},
            event_id=handover.event_id,
            order_id=handover.order_id,
        )
        await self._session.commit()
