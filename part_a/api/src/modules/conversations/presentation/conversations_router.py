"""The admin endpoint that shows what is still open in a brand's conversations."""

from fastapi import APIRouter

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
