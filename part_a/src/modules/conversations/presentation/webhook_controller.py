"""Passes a customer message to the message service."""

from src.modules.conversations.application.conversations_dto import (
    IncomingMessage,
    WebhookReplyDTO,
)
from src.modules.conversations.application.message_service import MessageService
from src.modules.conversations.presentation.webhook_schemas import WebhookRequest
from src.shared.domain.phone_numbers import normalise_phone_number


async def answer_message(
    message_service: MessageService, request_body: WebhookRequest
) -> WebhookReplyDTO:
    return await message_service.handle(
        IncomingMessage(
            event_id=request_body.event_id,
            phone=normalise_phone_number(request_body.raw_phone),
            seq=request_body.seq,
            sent_at=request_body.sent_at,
            text=request_body.text,
        )
    )
