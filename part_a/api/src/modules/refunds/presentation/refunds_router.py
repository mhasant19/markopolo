"""The admin endpoints for refunds: the approvals, the decisions, and what is unfinished."""

from uuid import UUID

from fastapi import APIRouter, Request, status

from src.modules.refunds.application.refunds_dto import PendingApprovalDTO, RefundDTO
from src.modules.refunds.presentation import refunds_controller
from src.modules.refunds.presentation.refunds_dependencies import TenantRefundRequestsService
from src.shared.presentation.protected_routes import AdminRoute

refunds_router = APIRouter(prefix="/admin/{tenant}/refunds", route_class=AdminRoute)


@refunds_router.get("/approvals")
async def get_approvals(refunds_service: TenantRefundRequestsService) -> list[PendingApprovalDTO]:
    return await refunds_controller.list_pending_approvals(refunds_service)


@refunds_router.post("/{refund_id}/approve", status_code=status.HTTP_204_NO_CONTENT)
async def post_approval(
    refunds_service: TenantRefundRequestsService, refund_id: UUID, request: Request
) -> None:
    await refunds_controller.approve_refund(refunds_service, refund_id, request.state.user)


@refunds_router.post("/{refund_id}/reject", status_code=status.HTTP_204_NO_CONTENT)
async def post_rejection(
    refunds_service: TenantRefundRequestsService, refund_id: UUID, request: Request
) -> None:
    await refunds_controller.reject_refund(refunds_service, refund_id, request.state.user)


@refunds_router.get("/unfinished")
async def get_unfinished(refunds_service: TenantRefundRequestsService) -> list[RefundDTO]:
    return await refunds_controller.list_unfinished_refunds(refunds_service)
