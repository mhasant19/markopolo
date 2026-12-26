"""Passes the requests of the support team to the conversation services."""

from uuid import UUID

from src.modules.conversations.application.conversations_dto import PendingWorkDTO
from src.modules.conversations.application.pending_work_service import PendingWorkService


async def list_pending_work(pending_work_service: PendingWorkService) -> PendingWorkDTO:
    return await pending_work_service.list_pending()


async def close_handover(
    pending_work_service: PendingWorkService, handover_id: UUID, admin_name: str
) -> None:
    await pending_work_service.close_handover(handover_id, admin_name)
