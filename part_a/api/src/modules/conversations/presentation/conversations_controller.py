"""Passes the requests of the support team to the conversation services."""

from src.modules.conversations.application.conversations_dto import PendingWorkDTO
from src.modules.conversations.application.pending_work_service import PendingWorkService


async def list_pending_work(pending_work_service: PendingWorkService) -> PendingWorkDTO:
    return await pending_work_service.list_pending()
