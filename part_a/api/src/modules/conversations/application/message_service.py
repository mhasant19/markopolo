"""Answers one customer message, from the moment it arrives to its stored reply."""

from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from src.config.constants import RECENT_MESSAGES_SHOWN_TO_MODEL
from src.modules.agent.application.intent import check_intent
from src.modules.agent.application.intent_reader import (
    CustomerMessage,
    IntentReader,
    IntentReading,
)
from src.modules.agent.application.keyword_reader import detect_language
from src.modules.agent.application.reply_templates import TemplateName, render_reply
from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.domain.audit_words import ActorType
from src.modules.conversations.application.conversations_dto import (
    IncomingMessage,
    WebhookReplyDTO,
)
from src.modules.conversations.application.message_decision import (
    MessageDecision,
    MessageSituation,
)
from src.modules.conversations.application.message_decision_service import (
    MessageDecisionService,
)
from src.modules.conversations.domain.conversation_rules import find_next_seq
from src.modules.conversations.domain.conversation_words import (
    FAILED_MESSAGE_REASON_PREFIX,
    EventStatus,
)
from src.modules.conversations.infrastructure.conversations_models import Event
from src.modules.conversations.infrastructure.conversations_query import ConversationsQuery
from src.modules.conversations.infrastructure.conversations_repository import (
    ConversationsRepository,
)
from src.modules.orders.application.orders_service import OrdersService
from src.modules.policies.application.policies_service import PoliciesService
from src.modules.policies.application.policy_check_service import PolicyCheckService
from src.modules.refunds.application.refund_requests_service import RefundRequestsService
from src.shared.domain.errors import ConflictError
from src.shared.infrastructure.logging.application_logger import application_logger


class MessageService:
    """Handles the messages of one tenant. All its work shares one database session.

    ponytail: the customer stays locked while the models are asked, so each message in flight
    holds one database connection. That is fine for 50 messages at once. Beyond the size of
    the connection pool, put the messages in a queue with workers.
    """

    def __init__(
        self,
        *,
        session: AsyncSession,
        tenant: str,
        intent_reader: IntentReader,
        policy_check_service: PolicyCheckService,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._intent_reader = intent_reader
        self._audit_service = AuditService(session)
        self._policies_service = PoliciesService(session, self._audit_service)
        self._orders_service = OrdersService(session, self._audit_service, policy_check_service)
        self._message_decision_service = MessageDecisionService(
            self._orders_service,
            RefundRequestsService(
                session=session,
                tenant=tenant,
                audit_service=self._audit_service,
                orders_service=self._orders_service,
                policy_check_service=policy_check_service,
            ),
        )
        self._conversations_query = ConversationsQuery(session)
        self._conversations_repository = ConversationsRepository(session)

    async def handle(self, message: IncomingMessage) -> WebhookReplyDTO:
        """Store the message and answer it. A message that was sent before is not repeated."""

        await self._conversations_repository.insert_event_unless_exists(
            event_id=message.event_id,
            phone=message.phone,
            seq=message.seq,
            sent_at=message.sent_at,
            text=message.text,
        )
        # From here the message is on record. If the app dies now, it is answered at the
        # next start.
        await self._session.commit()

        return await self.answer(message.event_id, message.phone)

    async def answer(self, event_id: str, phone: str) -> WebhookReplyDTO:
        """Answer a stored message, or return the answer it already has.

        This is the one place that catches every error, because the customer must always be
        told what happens next.
        """

        event = await self._take_event(event_id, phone)

        if event.status == EventStatus.DONE:
            return _repeat_reply(event)

        try:
            return await self._answer_event(event)
        except Exception as error:
            await self._session.rollback()
            application_logger.error("The message could not be handled", exc_info=error)

            return await self._apologise(event_id, phone, type(error).__name__)

    async def _take_event(self, event_id: str, phone: str) -> Event:
        """Wait for this customer's turn, and read the event as it is then."""

        await self._conversations_repository.lock_customer(self._tenant, phone)
        event = await self._conversations_query.find_event_for_update(event_id)

        # An id that was used for another customer would otherwise return their reply.
        if event is None or event.phone != phone:
            raise ConflictError("This event id belongs to another message")

        return event

    async def _answer_event(self, event: Event) -> WebhookReplyDTO:
        policy = await self._policies_service.get_policy_in_force(event.sent_at)
        orders = await self._orders_service.list_orders(event.phone)
        order_ids = [order.order_id for order in orders]
        next_seq = await self._conversations_query.find_next_seq(event.phone)
        newest_change = await self._conversations_query.find_newest_change(event.phone)

        reading = await self._intent_reader.read(
            CustomerMessage(
                tenant=self._tenant,
                text=event.text,
                policy_text=policy.body,
                orders=tuple(orders),
                recent_messages=tuple(
                    await self._conversations_query.find_recent_texts(
                        event.phone, RECENT_MESSAGES_SHOWN_TO_MODEL
                    )
                ),
            )
        )
        decision = await self._message_decision_service.decide(
            MessageSituation(
                event_id=event.event_id,
                phone=event.phone,
                seq=event.seq,
                next_seq=next_seq,
                sent_at=event.sent_at,
                checked_intent=check_intent(reading.intent, order_ids),
                policy=policy,
                orders=orders,
                newest_change_outcome=newest_change.outcome if newest_change else None,
            )
        )

        await self._store_decision(event, decision, policy.version)
        await self._record_reading(event, reading, decision, policy.version, order_ids)

        return await self._finish(
            event,
            next_seq,
            WebhookReplyDTO(
                event_id=event.event_id,
                reply=decision.reply,
                language=reading.intent.language,
                action=decision.action,
                handover=decision.handover_reason is not None,
                policy_version=policy.version,
                degraded=reading.is_degraded,
            ),
        )

    async def _store_decision(
        self, event: Event, decision: MessageDecision, policy_version: int
    ) -> None:
        action = decision.action

        if action is not None:
            await self._conversations_repository.insert_action(
                event_id=event.event_id,
                order_id=action.order_id,
                type=action.type,
                arguments=decision.action_arguments,
                outcome=action.outcome,
                policy_version=policy_version,
            )

        if decision.handover_reason is not None:
            await self._conversations_repository.insert_handover(
                event_id=event.event_id,
                phone=event.phone,
                order_id=action.order_id if action else None,
                reason=decision.handover_reason,
            )

    async def _record_reading(
        self,
        event: Event,
        reading: IntentReading,
        decision: MessageDecision,
        policy_version: int,
        order_ids: list[str],
    ) -> None:
        """Write to the audit what the reader saw, and what came of it."""

        is_model = reading.prompt_version is not None

        await self._audit_service.record_decision(
            actor_type=ActorType.MODEL if is_model else ActorType.RULE,
            actor_name=f"{reading.reader_name}, reader prompt {reading.prompt_version}"
            if is_model
            else reading.reader_name,
            decision=(
                decision.action.outcome if decision.action else decision.template or "answered"
            ),
            inputs={
                "message": event.text,
                "order_ids_shown": order_ids,
                "intent": reading.intent.model_dump(mode="json"),
                "is_degraded": reading.is_degraded,
            },
            event_id=event.event_id,
            order_id=decision.action.order_id if decision.action else None,
            policy_version=policy_version,
            cost_usd=reading.cost_usd,
            latency_ms=reading.latency_ms,
        )

    async def _apologise(self, event_id: str, phone: str, error_name: str) -> WebhookReplyDTO:
        """Pass a message that failed to a human, and tell the customer so."""

        # The rollback let go of the lock. A copy of the message may have been answered since.
        event = await self._take_event(event_id, phone)

        if event.status == EventStatus.DONE:
            return _repeat_reply(event)

        language = detect_language(event.text)
        await self._conversations_repository.insert_handover(
            event_id=event_id,
            phone=phone,
            reason=f"{FAILED_MESSAGE_REASON_PREFIX} {error_name}",
        )

        return await self._finish(
            event,
            await self._conversations_query.find_next_seq(phone),
            WebhookReplyDTO(
                event_id=event_id,
                reply=render_reply(TemplateName.SOMETHING_WENT_WRONG, language),
                language=language,
                action=None,
                handover=True,
                policy_version=None,
                degraded=True,
            ),
        )

    async def _finish(self, event: Event, next_seq: int, reply: WebhookReplyDTO) -> WebhookReplyDTO:
        """Store the reply together with everything the message changed, and commit."""

        await self._conversations_repository.set_next_seq(
            event.phone, find_next_seq(event.seq, next_seq)
        )
        await self._conversations_repository.finish_event(
            event.event_id, reply.model_dump(mode="json"), datetime.now(UTC)
        )
        await self._session.commit()

        application_logger.info(
            "The message is answered",
            action=reply.action.type if reply.action else None,
            outcome=reply.action.outcome if reply.action else None,
            handover=reply.handover,
            degraded=reply.degraded,
        )

        return reply


def _repeat_reply(event: Event) -> WebhookReplyDTO:
    return WebhookReplyDTO.model_validate(event.reply).model_copy(update={"duplicate": True})
