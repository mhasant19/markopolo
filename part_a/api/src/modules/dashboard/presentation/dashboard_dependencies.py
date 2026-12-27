"""Gives the dashboard endpoint its service."""

from typing import Annotated

from fastapi import Depends

from src.modules.audit.application.audit_service import AuditService
from src.modules.conversations.application.message_figures_service import MessageFiguresService
from src.modules.dashboard.application.dashboard_service import DashboardService
from src.modules.refunds.presentation.refunds_dependencies import TenantRefundRequestsService
from src.shared.presentation.tenant_session_dependency import AdminTenantSession


async def provide_dashboard_service(
    session: AdminTenantSession, refund_requests_service: TenantRefundRequestsService
) -> DashboardService:
    return DashboardService(
        AuditService(session), MessageFiguresService(session), refund_requests_service
    )


TenantDashboardService = Annotated[DashboardService, Depends(provide_dashboard_service)]
