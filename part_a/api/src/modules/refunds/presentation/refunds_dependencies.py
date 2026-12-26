"""Gives a refund endpoint its service."""

from typing import Annotated

from fastapi import Depends, Request

from src.modules.audit.application.audit_service import AuditService
from src.modules.orders.application.orders_service import OrdersService
from src.modules.refunds.application.refund_requests_service import RefundRequestsService
from src.shared.presentation.tenant_session_dependency import AdminTenantSession


async def provide_refund_requests_service(
    session: AdminTenantSession, request: Request
) -> RefundRequestsService:
    audit_service = AuditService(session)
    policy_check_service = request.app.state.policy_check_service

    return RefundRequestsService(
        session=session,
        tenant=request.state.tenant,
        audit_service=audit_service,
        orders_service=OrdersService(session, audit_service, policy_check_service),
        policy_check_service=policy_check_service,
    )


TenantRefundRequestsService = Annotated[
    RefundRequestsService, Depends(provide_refund_requests_service)
]
