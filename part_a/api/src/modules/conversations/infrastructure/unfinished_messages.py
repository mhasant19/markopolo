"""Answers the messages that a crash left without a reply."""

from sqlalchemy.ext.asyncio import AsyncEngine

from src.modules.agent.application.intent_reader import IntentReader
from src.modules.conversations.application.message_service import MessageService
from src.modules.conversations.infrastructure.conversations_query import ConversationsQuery
from src.modules.policies.application.policy_check_service import PolicyCheckService
from src.shared.infrastructure.logging.application_logger import (
    add_to_log_context,
    application_logger,
    start_log_context,
)
from src.shared.infrastructure.persistence.database import list_tenants, open_tenant_session


async def answer_unfinished_messages(
    engine: AsyncEngine, intent_reader: IntentReader, policy_check_service: PolicyCheckService
) -> None:
    """Go through all tenants once. Run this when the app starts.

    It is safe to answer these messages again, because nothing they caused was committed. New
    messages may arrive meanwhile: the lock on the customer keeps each from being done twice.
    """

    start_log_context()

    try:
        unfinished_messages = await _find_unfinished_messages(engine)
    except Exception as error:
        # Nobody waits for this task, so the error would otherwise be lost.
        application_logger.error("Unfinished messages could not be read", exc_info=error)
        return

    for tenant, event_id, phone in unfinished_messages:
        add_to_log_context(tenant=tenant, event_id=event_id)

        try:
            async with await open_tenant_session(engine, tenant) as session:
                await MessageService(
                    session=session,
                    tenant=tenant,
                    intent_reader=intent_reader,
                    policy_check_service=policy_check_service,
                ).answer(event_id, phone)
        except Exception as error:
            # One message that cannot even be passed to a human must not stop the rest.
            application_logger.error("An unfinished message could not be answered", exc_info=error)


async def _find_unfinished_messages(engine: AsyncEngine) -> list[tuple[str, str, str]]:
    """Return the tenant, event id and phone of each message that has no reply."""

    unfinished_messages = []

    for tenant in await list_tenants(engine):
        async with await open_tenant_session(engine, tenant) as session:
            unfinished_messages += [
                (tenant, event.event_id, event.phone)
                for event in await ConversationsQuery(session).find_unfinished_events()
            ]

    return unfinished_messages
