"""What is known about a message, what it leads to, and how that is told to the customer."""

from dataclasses import dataclass, field, replace
from datetime import datetime
from typing import Any

from src.modules.agent.application.intent import CheckedIntent, Intent
from src.modules.agent.application.policy_answer_safety import is_policy_answer_safe
from src.modules.agent.application.reply_templates import (
    TemplateName,
    describe_status,
    render_reply,
)
from src.modules.conversations.application.conversations_dto import ActionDTO
from src.modules.conversations.domain.conversation_words import ActionOutcome, ActionType
from src.modules.orders.application.orders_dto import OrderDTO
from src.modules.orders.domain.order_words import OrderStatus
from src.modules.policies.application.policies_dto import PolicyDTO

# After these the policy can tell the customer what to do next, such as sending a photo.
_TEMPLATES_WITH_POLICY_ANSWER = frozenset(
    {
        TemplateName.ORDER_STATUS,
        TemplateName.REFUND_PENDING_APPROVAL,
        TemplateName.CANCEL_REFUSED,
        TemplateName.ADDRESS_REFUSED,
    }
)


@dataclass(frozen=True, kw_only=True)
class MessageSituation:
    """Everything a decision about one message rests on."""

    event_id: str
    phone: str
    seq: int
    # One more than the highest seq handled for this customer before.
    next_seq: int
    sent_at: datetime
    checked_intent: CheckedIntent
    policy: PolicyDTO
    # The customer's own orders.
    orders: list[OrderDTO]
    # What came of the last change the customer asked for. None when there was none.
    newest_change_outcome: ActionOutcome | None


@dataclass(frozen=True, kw_only=True)
class MessageDecision:
    reply: str
    # None when the reply is the model's own answer about the policy.
    template: TemplateName | None
    # None when the message caused none.
    action: ActionDTO | None = None
    # What the action was asked to do, for example the new address.
    action_arguments: dict[str, Any] = field(default_factory=dict)
    # Why a human must take over. None when nobody has to.
    handover_reason: str | None = None


def answer_policy_question(situation: MessageSituation) -> MessageDecision:
    answer = _find_safe_policy_answer(situation)

    if answer is None:
        return decide_without_action(
            situation.checked_intent.intent,
            TemplateName.NEEDS_HUMAN,
            handover_reason="there is no safe answer to a question about the policy",
        )

    return MessageDecision(reply=answer, template=None)


def list_orders(intent: Intent, orders: list[OrderDTO]) -> MessageDecision:
    if not orders:
        return decide_with_action(intent, TemplateName.ORDER_NOT_FOUND, ActionOutcome.NOT_FOUND)

    lines = [
        f"- {order.order_id} ({order.item}): "
        + (
            render_reply(TemplateName.ORDER_BEING_CHECKED, intent.language)
            if order.is_untrusted
            else describe_status(OrderStatus(order.status), intent.language)
        )
        for order in orders
    ]

    return decide_with_action(
        intent, TemplateName.ORDER_LIST, ActionOutcome.EXECUTED, orders="\n".join(lines)
    )


def decide_about(
    situation: MessageSituation,
    order: OrderDTO,
    template: TemplateName,
    outcome: str,
    action_arguments: dict[str, Any] | None = None,
) -> MessageDecision:
    """Word what came of a request about one order."""

    intent = situation.checked_intent.intent
    needs_human = outcome == ActionOutcome.NEEDS_HUMAN
    decision = MessageDecision(
        reply=render_for_order(template, intent, order),
        template=template,
        action=_build_action(intent, ActionOutcome(outcome)),
        action_arguments=action_arguments or {},
        handover_reason=f"the {intent.intent} needs a human" if needs_human else None,
    )
    policy_answer = _find_safe_policy_answer(situation)

    if policy_answer is not None and template in _TEMPLATES_WITH_POLICY_ANSWER:
        return add_sentence(decision, policy_answer)

    return decision


def decide_with_action(
    intent: Intent,
    template: TemplateName,
    outcome: ActionOutcome,
    handover_reason: str | None = None,
    **blanks: str,
) -> MessageDecision:
    return MessageDecision(
        reply=render_reply(template, intent.language, **blanks),
        template=template,
        action=_build_action(intent, outcome),
        handover_reason=handover_reason,
    )


def decide_without_action(
    intent: Intent, template: TemplateName, handover_reason: str | None = None
) -> MessageDecision:
    return MessageDecision(
        reply=render_reply(template, intent.language),
        template=template,
        handover_reason=handover_reason,
    )


def _build_action(intent: Intent, outcome: ActionOutcome) -> ActionDTO:
    return ActionDTO(type=ActionType(intent.intent), outcome=outcome, order_id=intent.order_id)


def render_for_order(template: TemplateName, intent: Intent, order: OrderDTO) -> str:
    # The words for the status are only looked up when they are used, because an untrusted
    # order has none. Its replies never mention the status.
    status = (
        "" if order.is_untrusted else describe_status(OrderStatus(order.status), intent.language)
    )

    return render_reply(
        template,
        intent.language,
        order_id=order.order_id,
        item=order.item,
        status=status,
        amount=f"{order.total_bdt:,}",
    )


def _find_safe_policy_answer(situation: MessageSituation) -> str | None:
    """Return what the model wrote about the policy, or None when it must not be sent."""

    answer = situation.checked_intent.intent.policy_answer

    if answer is None or not is_policy_answer_safe(
        answer,
        policy_text=situation.policy.body,
        customer_order_ids=[order.order_id for order in situation.orders],
        customer_phone=situation.phone,
    ):
        return None

    return answer


def add_withdrawal(intent: Intent, decision: MessageDecision) -> MessageDecision:
    """Tell a human that the customer takes back something that was already set in motion."""

    team_sentence = render_reply(TemplateName.HANDOVER_OPENED, intent.language)
    reason = "the customer took back a request that was already carried out"

    # With nothing else to say, "What do you need?" would be the wrong question. A reply that
    # already announces a human needs no second one.
    if decision.template == TemplateName.OTHER_HELP:
        return MessageDecision(
            reply=team_sentence, template=TemplateName.HANDOVER_OPENED, handover_reason=reason
        )

    if decision.handover_reason is not None:
        return replace(decision, handover_reason=f"{decision.handover_reason}; {reason}")

    return replace(add_sentence(decision, team_sentence), handover_reason=reason)


def add_sentence(decision: MessageDecision, sentence: str) -> MessageDecision:
    return replace(decision, reply=f"{decision.reply} {sentence}")
