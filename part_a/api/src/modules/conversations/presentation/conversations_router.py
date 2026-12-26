"""The admin endpoints that show what is still open in a brand's conversations and close it."""

from uuid import UUID

from fastapi import APIRouter, Request, status

from src.modules.conversations.application.conversations_dto import PendingWorkDTO
from src.modules.conversations.presentation import conversations_controller
from src.modules.conversations.presentation.conversations_dependencies import (
    TenantPendingWorkService,
)
from src.shared.presentation.protected_routes import AdminRoute

conversations_router = APIRouter(prefix="/admin/{tenant}/conversations", route_class=AdminRoute)


@conversations_router.get("/pending")
async def get_pending_work(pending_work_service: TenantPendingWorkService) -> PendingWorkDTO:
    return await conversations_controller.list_pending_work(pending_work_service)


@conversations_router.post("/handovers/{handover_id}/close", status_code=status.HTTP_204_NO_CONTENT)
async def post_handover_closing(
    pending_work_service: TenantPendingWorkService, handover_id: UUID, request: Request
) -> None:
    await conversations_controller.close_handover(
        pending_work_service, handover_id, request.state.user
    )
