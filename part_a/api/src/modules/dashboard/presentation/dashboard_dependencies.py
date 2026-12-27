"""Gives the dashboard endpoint its service."""

from typing import Annotated

from fastapi import Depends

from src.modules.audit.application.audit_service import AuditService
from src.modules.conversations.application.message_figures_service import MessageFiguresService
from src.modules.dashboard.application.dashboard_service import DashboardService
from src.shared.presentation.tenant_session_dependency import AdminTenantSession


async def provide_dashboard_service(session: AdminTenantSession) -> DashboardService:
    return DashboardService(AuditService(session), MessageFiguresService(session))


TenantDashboardService = Annotated[DashboardService, Depends(provide_dashboard_service)]
