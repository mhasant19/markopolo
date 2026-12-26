"""Passes the requests of approvers to the refund service."""

from uuid import UUID

from src.modules.refunds.application.refund_requests_service import RefundRequestsService
from src.modules.refunds.application.refunds_dto import PendingApprovalDTO, RefundDTO


async def list_pending_approvals(
    refunds_service: RefundRequestsService,
) -> list[PendingApprovalDTO]:
    return await refunds_service.list_pending_approvals()


async def approve_refund(
    refunds_service: RefundRequestsService, refund_id: UUID, admin_name: str
) -> None:
    await refunds_service.approve(refund_id, admin_name)


async def reject_refund(
    refunds_service: RefundRequestsService, refund_id: UUID, admin_name: str
) -> None:
    await refunds_service.reject(refund_id, admin_name)


async def list_unfinished_refunds(refunds_service: RefundRequestsService) -> list[RefundDTO]:
    return await refunds_service.list_unfinished()
