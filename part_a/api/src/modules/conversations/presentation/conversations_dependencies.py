"""Gives a conversations endpoint its service."""

from typing import Annotated

from fastapi import Depends

from src.modules.audit.application.audit_service import AuditService
from src.modules.conversations.application.pending_work_service import PendingWorkService
from src.shared.presentation.tenant_session_dependency import AdminTenantSession


async def provide_pending_work_service(session: AdminTenantSession) -> PendingWorkService:
    return PendingWorkService(session, AuditService(session))


TenantPendingWorkService = Annotated[PendingWorkService, Depends(provide_pending_work_service)]
