"""Gives the webhook the message service of the tenant that its body names."""

from collections.abc import AsyncIterator
from typing import Annotated

from fastapi import Depends, Request

from src.modules.conversations.application.message_service import MessageService
from src.modules.conversations.presentation.webhook_schemas import WebhookRequest
from src.shared.infrastructure.logging.application_logger import add_to_log_context
from src.shared.infrastructure.persistence.database import open_tenant_session


async def provide_message_service(
    request_body: WebhookRequest, request: Request
) -> AsyncIterator[MessageService]:
    """Open the tenant's session, and close it once the message is answered."""

    app_state = request.app.state
    tenant = request_body.tenant

    async with await open_tenant_session(app_state.database_engine, tenant) as session:
        request.state.tenant = tenant
        add_to_log_context(tenant=tenant, event_id=request_body.event_id)

        yield MessageService(
            session=session,
            tenant=tenant,
            intent_reader=app_state.intent_reader,
            policy_check_service=app_state.policy_check_service,
        )


TenantMessageService = Annotated[MessageService, Depends(provide_message_service)]
