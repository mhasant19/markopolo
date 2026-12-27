"""Counts how the messages of one brand were handled."""

from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import AsyncSession

from src.config.constants import MESSAGE_STUCK_AFTER_SECONDS
from src.modules.conversations.application.conversations_dto import MessageFiguresDTO
from src.modules.conversations.infrastructure.conversations_query import ConversationsQuery


class MessageFiguresService:
    def __init__(self, session: AsyncSession) -> None:
        self._conversations_query = ConversationsQuery(session)

    async def summarise(self, since: datetime) -> MessageFiguresDTO:
        """Return the figures of the messages that arrived from `since` until now.

        A stuck message is counted whenever it arrived, because it still needs someone.
        """

        stuck_before = datetime.now(UTC) - timedelta(seconds=MESSAGE_STUCK_AFTER_SECONDS)
        summary = await self._conversations_query.summarise_messages(since)

        return MessageFiguresDTO(
            message_count=summary.message_count,
            failed_message_count=await self._conversations_query.count_failed_messages(since),
            degraded_message_count=summary.degraded_message_count,
            stuck_message_count=await self._conversations_query.count_stuck_messages(stuck_before),
            average_wait_ms=summary.average_wait_ms,
            p95_wait_ms=summary.p95_wait_ms,
        )
