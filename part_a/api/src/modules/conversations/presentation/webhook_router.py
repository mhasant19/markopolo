"""The endpoint that customer messages are sent to."""

from fastapi import APIRouter

from src.modules.conversations.application.conversations_dto import WebhookReplyDTO
from src.modules.conversations.presentation import webhook_controller
from src.modules.conversations.presentation.webhook_dependencies import TenantMessageService
from src.modules.conversations.presentation.webhook_schemas import WebhookRequest
from src.shared.presentation.protected_routes import WebhookRoute

webhook_router = APIRouter(route_class=WebhookRoute)


@webhook_router.post("/webhook")
async def post_message(
    message_service: TenantMessageService, request_body: WebhookRequest
) -> WebhookReplyDTO:
    return await webhook_controller.answer_message(message_service, request_body)
