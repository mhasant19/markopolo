"""Decides what a message leads to. The model has only said what the customer wants."""

from datetime import timedelta, timezone

from src.config.constants import ADDRESS_MAX_CHARACTERS
from src.modules.agent.application.intent import IntentName
from src.modules.agent.application.reply_templates import TemplateName
from src.modules.conversations.application.message_decision import (
    MessageDecision,
    MessageSituation,
    add_sentence,
    add_withdrawal,
    answer_policy_question,
    decide_about,
    decide_with_action,
    decide_without_action,
    list_orders,
    render_for_order,
)
from src.modules.conversations.domain.conversation_rules import must_be_skipped
from src.modules.conversations.domain.conversation_words import ActionOutcome
from src.modules.orders.application.orders_dto import OrderDTO
from src.modules.orders.application.orders_service import OrdersService
from src.modules.orders.domain.order_words import OrderChangeOutcome
from src.modules.refunds.application.refund_requests_service import RefundRequestsService
from src.modules.refunds.domain.refund_words import RefundRequestOutcome, RefusalReason

# A policy counts in the brands' own days. Bangladesh has no summer time.
_BANGLADESH_TIME = timezone(timedelta(hours=6))

_INTENTS_ABOUT_AN_ORDER = frozenset(
    {
        IntentName.ORDER_LOOKUP,
        IntentName.CANCELLATION,
        IntentName.ADDRESS_CHANGE,
        IntentName.REFUND_REQUEST,
    }
)

_CANCELLATION_TEMPLATES = {
    OrderChangeOutcome.EXECUTED: TemplateName.CANCEL_DONE,
    OrderChangeOutcome.REFUSED: TemplateName.CANCEL_REFUSED,
    OrderChangeOutcome.ALREADY_DONE: TemplateName.ALREADY_CANCELLED,
    OrderChangeOutcome.NEEDS_HUMAN: TemplateName.NEEDS_HUMAN,
    OrderChangeOutcome.NOT_FOUND: TemplateName.ORDER_NOT_FOUND,
}
_ADDRESS_TEMPLATES = {
    OrderChangeOutcome.EXECUTED: TemplateName.ADDRESS_CHANGED,
    OrderChangeOutcome.REFUSED: TemplateName.ADDRESS_REFUSED,
    OrderChangeOutcome.NEEDS_HUMAN: TemplateName.NEEDS_HUMAN,
    OrderChangeOutcome.NOT_FOUND: TemplateName.ORDER_NOT_FOUND,
}
_REFUND_TEMPLATES = {
    RefundRequestOutcome.PENDING_APPROVAL: TemplateName.REFUND_PENDING_APPROVAL,
    RefundRequestOutcome.AUTO_APPROVED: TemplateName.REFUND_AUTO_APPROVED,
    RefundRequestOutcome.ALREADY_REQUESTED: TemplateName.REFUND_ALREADY_REQUESTED,
    RefundRequestOutcome.REFUSED: TemplateName.REFUND_REFUSED,
    RefundRequestOutcome.NEEDS_HUMAN: TemplateName.NEEDS_HUMAN,
    RefundRequestOutcome.NOT_FOUND: TemplateName.ORDER_NOT_FOUND,
}

# What a customer may want undone after it was asked for.
_OUTCOMES_TO_TAKE_BACK = frozenset(
    {ActionOutcome.EXECUTED, ActionOutcome.PENDING_APPROVAL, ActionOutcome.AUTO_APPROVED}
)


class MessageDecisionService:
    """Carries out what may be done, and words the reply. The caller commits."""

    def __init__(
        self, orders_service: OrdersService, refund_requests_service: RefundRequestsService
    ) -> None:
        self._orders_service = orders_service
        self._refund_requests_service = refund_requests_service

    async def decide(self, situation: MessageSituation) -> MessageDecision:
        decision = await self._decide_by_intent(situation)

        if (
            situation.checked_intent.intent.withdraws_previous_request
            and situation.newest_change_outcome in _OUTCOMES_TO_TAKE_BACK
        ):
            return add_withdrawal(situation.checked_intent.intent, decision)

        return decision

    async def _decide_by_intent(self, situation: MessageSituation) -> MessageDecision:
        intent = situation.checked_intent.intent

        if must_be_skipped(intent.intent, situation.seq, situation.next_seq):
            return decide_with_action(
                intent,
                TemplateName.LATE_MESSAGE,
                ActionOutcome.SKIPPED_LATE,
                handover_reason="the request arrived after a newer message",
            )

        if intent.intent in _INTENTS_ABOUT_AN_ORDER:
            return await self._decide_about_order(situation)

        if intent.intent == IntentName.POLICY_QUESTION:
            return answer_policy_question(situation)

        if intent.intent == IntentName.HANDOVER:
            return decide_with_action(
                intent,
                TemplateName.HANDOVER_OPENED,
                ActionOutcome.OPENED,
                handover_reason="the message was passed on to a human",
            )

        return decide_without_action(intent, TemplateName.OTHER_HELP)

    async def _decide_about_order(self, situation: MessageSituation) -> MessageDecision:
        intent = situation.checked_intent.intent
        order = next(
            (order for order in situation.orders if order.order_id == intent.order_id), None
        )

        if situation.checked_intent.is_order_not_found:
            return decide_with_action(intent, TemplateName.ORDER_NOT_FOUND, ActionOutcome.NOT_FOUND)

        if order is None:
            if intent.intent == IntentName.ORDER_LOOKUP:
                return list_orders(intent, situation.orders)

            return decide_without_action(intent, TemplateName.WHICH_ORDER)

        if intent.intent == IntentName.ORDER_LOOKUP:
            return await self._look_up(situation, order)

        if intent.intent == IntentName.REFUND_REQUEST:
            return await self._request_refund(situation, order)

        return await self._change_order(situation, order)

    async def _look_up(self, situation: MessageSituation, order: OrderDTO) -> MessageDecision:
        intent = situation.checked_intent.intent

        if order.is_untrusted:
            return decide_with_action(
                intent,
                TemplateName.NEEDS_HUMAN,
                ActionOutcome.NEEDS_HUMAN,
                handover_reason="the data of the order cannot be trusted",
            )

        decision = decide_about(situation, order, TemplateName.ORDER_STATUS, ActionOutcome.EXECUTED)

        if await self._refund_requests_service.has_refund(order.order_id):
            refund_sentence = render_for_order(TemplateName.REFUND_ALREADY_REQUESTED, intent, order)

            return add_sentence(decision, refund_sentence)

        return decision

    async def _change_order(self, situation: MessageSituation, order: OrderDTO) -> MessageDecision:
        """Cancel the order or change its address."""

        intent = situation.checked_intent.intent
        values = {
            "order_id": order.order_id,
            "phone": situation.phone,
            "policy": situation.policy,
            "message_date": situation.sent_at.astimezone(_BANGLADESH_TIME).date(),
            "event_id": situation.event_id,
        }

        if intent.intent == IntentName.CANCELLATION:
            change = await self._orders_service.cancel_order(**values)

            return decide_about(
                situation, order, _CANCELLATION_TEMPLATES[change.outcome], change.outcome
            )

        if not intent.new_address or len(intent.new_address) > ADDRESS_MAX_CHARACTERS:
            return decide_without_action(intent, TemplateName.ADDRESS_MISSING)

        change = await self._orders_service.change_address(**values, new_address=intent.new_address)

        return decide_about(
            situation,
            order,
            _ADDRESS_TEMPLATES[change.outcome],
            change.outcome,
            {"new_address": intent.new_address},
        )

    async def _request_refund(
        self, situation: MessageSituation, order: OrderDTO
    ) -> MessageDecision:
        intent = situation.checked_intent.intent
        result = await self._refund_requests_service.request_refund(
            order_id=order.order_id,
            phone=situation.phone,
            reason=intent.refund_reason,
            policy=situation.policy,
            message_date=situation.sent_at.astimezone(_BANGLADESH_TIME).date(),
            event_id=situation.event_id,
        )
        template = _REFUND_TEMPLATES[result.outcome]

        if result.refusal_reason == RefusalReason.NOT_DELIVERED:
            template = TemplateName.REFUND_NOT_DELIVERED

        return decide_about(
            situation, order, template, result.outcome, {"refund_reason": intent.refund_reason}
        )
