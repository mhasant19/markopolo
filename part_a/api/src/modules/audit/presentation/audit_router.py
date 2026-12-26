"""The admin endpoint that shows why something was decided."""

from fastapi import APIRouter

from src.modules.audit.application.audit_dto import AuditEntryDTO
from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.presentation import audit_controller
from src.shared.presentation.protected_routes import AdminRoute
from src.shared.presentation.tenant_session_dependency import AdminTenantSession

audit_router = APIRouter(prefix="/admin/{tenant}", route_class=AdminRoute)


@audit_router.get("/audit")
async def get_audit(
    session: AdminTenantSession, order_id: str | None = None, event_id: str | None = None
) -> list[AuditEntryDTO]:
    return await audit_controller.list_audit_entries(AuditService(session), order_id, event_id)
