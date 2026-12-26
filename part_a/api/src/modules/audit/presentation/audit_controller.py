"""Checks audit requests and passes them to the audit service."""

from src.modules.audit.application.audit_dto import AuditEntryDTO
from src.modules.audit.application.audit_service import AuditService
from src.shared.domain.errors import InvalidRequestError


async def list_audit_entries(
    audit_service: AuditService, order_id: str | None, event_id: str | None
) -> list[AuditEntryDTO]:
    """Return the entries of the one order or the one event that was asked for."""

    if order_id and not event_id:
        return await audit_service.list_order_entries(order_id)

    if event_id and not order_id:
        return await audit_service.list_event_entries(event_id)

    raise InvalidRequestError("Give either order_id or event_id, and not both")
