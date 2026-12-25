"""Finds a customer's orders, and cancels them or changes their address."""

from collections.abc import Awaitable, Callable
from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from src.config.constants import ADDRESS_MAX_CHARACTERS
from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.domain.audit_words import ActorType
from src.modules.orders.application.orders_dto import OrderChangeDTO, OrderDTO
from src.modules.orders.domain.order_rules import can_still_change, is_untrusted_order
from src.modules.orders.domain.order_words import OrderChangeOutcome, OrderStatus
from src.modules.orders.infrastructure.orders_models import Order
from src.modules.orders.infrastructure.orders_query import OrdersQuery
from src.modules.orders.infrastructure.orders_repository import OrdersRepository
from src.modules.policies.application.decision_audit import describe_decision, name_judges
from src.modules.policies.application.policies_dto import PolicyDTO
from src.modules.policies.application.policy_check_service import PolicyCheckService
from src.modules.policies.domain.policy_words import PolicyAction, PolicyOutcome
from src.shared.domain.errors import InvalidRequestError


class OrdersService:
    """Everything that can be done with an order. Nothing here commits: the caller does."""

    def __init__(
        self,
        session: AsyncSession,
        audit_service: AuditService,
        policy_check_service: PolicyCheckService,
    ) -> None:
        self._audit_service = audit_service
        self._policy_check_service = policy_check_service
        self._orders_query = OrdersQuery(session)
        self._orders_repository = OrdersRepository(session)

    async def list_orders(self, phone: str) -> list[OrderDTO]:
        """Return all orders of the customer, the newest first."""

        return [_to_dto(order) for order in await self._orders_query.find_by_phone(phone)]

    async def get_order(self, order_id: str, phone: str) -> OrderDTO | None:
        """Return the order, or None when this customer has no order with that id."""

        order = await self._orders_query.find_one(order_id, phone)

        return None if order is None else _to_dto(order)

    async def cancel_order(
        self, *, order_id: str, phone: str, policy: PolicyDTO, message_date: date, event_id: str
    ) -> OrderChangeDTO:
        """Cancel the order if the rules and the brand's policy allow it."""

        async def cancel(seen_status: str) -> bool:
            return await self._orders_repository.mark_cancelled(order_id, phone, seen_status)

        return await self._change_order(
            PolicyAction.CANCELLATION, cancel, order_id, phone, policy, message_date, event_id
        )

    async def change_address(
        self,
        *,
        order_id: str,
        phone: str,
        new_address: str,
        policy: PolicyDTO,
        message_date: date,
        event_id: str,
    ) -> OrderChangeDTO:
        """Send the order to a new address if the rules and the brand's policy allow it."""

        new_address = new_address.strip()

        if not new_address or len(new_address) > ADDRESS_MAX_CHARACTERS:
            raise InvalidRequestError(
                f"The new address must have 1 to {ADDRESS_MAX_CHARACTERS} characters"
            )

        async def change(seen_status: str) -> bool:
            return await self._orders_repository.change_address(
                order_id, phone, seen_status, new_address
            )

        return await self._change_order(
            PolicyAction.ADDRESS_CHANGE, change, order_id, phone, policy, message_date, event_id
        )

    async def _change_order(
        self,
        action: PolicyAction,
        apply_change: Callable[[str], Awaitable[bool]],
        order_id: str,
        phone: str,
        policy: PolicyDTO,
        message_date: date,
        event_id: str,
    ) -> OrderChangeDTO:
        """Decide about a change, make it if it is allowed, and record why.

        `apply_change` is given the status the decision was based on, and returns False when
        the order no longer has it.
        """

        order = await self.get_order(order_id, phone)

        if order is None:
            return OrderChangeDTO(outcome=OrderChangeOutcome.NOT_FOUND)

        decision = None
        ruling = _rule_out(order, action)

        if ruling is not None:
            outcome, reason = ruling
        else:
            decision = await self._policy_check_service.check_action(
                policy_text=policy.body,
                action=action,
                order=order.to_order_details(),
                message_date=message_date,
            )
            outcome, reason = OrderChangeOutcome.EXECUTED, "policy"

            if decision.outcome != PolicyOutcome.ALLOWED:
                outcome = OrderChangeOutcome(decision.outcome)
            elif not await apply_change(order.status):
                outcome, reason = OrderChangeOutcome.NEEDS_HUMAN, "order changed in between"

        await self._audit_service.record_decision(
            actor_type=ActorType.MODEL if decision else ActorType.RULE,
            actor_name=name_judges(decision) if decision else "order rule",
            decision=outcome,
            inputs={"action": action, "reason": reason}
            | order.to_audit_inputs()
            | (describe_decision(decision) if decision else {}),
            event_id=event_id,
            order_id=order.order_id,
            policy_version=policy.version,
            cost_usd=decision.total_cost_usd if decision else None,
            latency_ms=decision.total_latency_ms if decision else None,
        )

        return OrderChangeDTO(outcome=outcome, order=order, policy_decision=decision)


def _rule_out(order: OrderDTO, action: PolicyAction) -> tuple[OrderChangeOutcome, str] | None:
    """Return the outcome and its reason when the policy need not be asked, else None."""

    if order.is_untrusted:
        return OrderChangeOutcome.NEEDS_HUMAN, "untrusted order"

    if action == PolicyAction.CANCELLATION and order.status == OrderStatus.CANCELLED:
        return OrderChangeOutcome.ALREADY_DONE, "already cancelled"

    if not can_still_change(order.status):
        return OrderChangeOutcome.REFUSED, "order can no longer change"

    return None


def _to_dto(order: Order) -> OrderDTO:
    return OrderDTO(
        order_id=order.order_id,
        item=order.item,
        quantity=order.qty,
        total_bdt=order.total_bdt,
        order_date=order.order_date,
        status=order.status,
        payment=order.payment,
        is_untrusted=is_untrusted_order(order.status, order.total_bdt),
    )
