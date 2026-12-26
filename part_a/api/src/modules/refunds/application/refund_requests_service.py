"""Takes refund requests from customers and decisions from approvers."""

from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.domain.audit_words import ActorType
from src.modules.orders.application.orders_dto import OrderDTO
from src.modules.orders.application.orders_service import OrdersService
from src.modules.policies.application.decision_audit import describe_decision, name_judges
from src.modules.policies.application.policies_dto import PolicyDTO
from src.modules.policies.application.policy_check_service import PolicyCheckService
from src.modules.policies.domain.policy_decision import PolicyDecision
from src.modules.policies.domain.policy_words import PolicyAction
from src.modules.refunds.application.refunds_dto import (
    PendingApprovalDTO,
    RefundDTO,
    RefundRequestDTO,
)
from src.modules.refunds.domain.refund_rules import (
    Refundability,
    build_idempotency_key,
    check_refundability,
    choose_first_status,
    find_statuses_before,
)
from src.modules.refunds.domain.refund_words import (
    RefundReason,
    RefundRequestOutcome,
    RefundStatus,
    RefusalReason,
)
from src.modules.refunds.infrastructure.refunds_query import RefundsQuery
from src.modules.refunds.infrastructure.refunds_repository import RefundsRepository
from src.shared.domain.errors import ConflictError, NotFoundError

_AUTOMATIC_APPROVER = "under-limit rule"


class RefundRequestsService:
    """Decides whether a refund may be paid. Paying it is the work of another service."""

    def __init__(
        self,
        *,
        session: AsyncSession,
        tenant: str,
        audit_service: AuditService,
        orders_service: OrdersService,
        policy_check_service: PolicyCheckService,
    ) -> None:
        self._session = session
        self._tenant = tenant
        self._audit_service = audit_service
        self._orders_service = orders_service
        self._policy_check_service = policy_check_service
        self._refunds_query = RefundsQuery(session)
        self._refunds_repository = RefundsRepository(session)

    async def request_refund(
        self,
        *,
        order_id: str,
        phone: str,
        reason: RefundReason,
        policy: PolicyDTO,
        message_date: date,
        event_id: str,
    ) -> RefundRequestDTO:
        """Create a refund of the order's full total if it may be paid back.

        This does not commit. The caller does, together with the reply to the customer.
        """

        order = await self._orders_service.get_order(order_id, phone)

        if order is None:
            return RefundRequestDTO(outcome=RefundRequestOutcome.NOT_FOUND)

        result, decided_by = await self._rule_out(order) or (
            await self._decide_by_policy(order, reason, policy, message_date, event_id),
            "policy",
        )
        await self._record_request(result, order, reason, policy, event_id, decided_by)

        return result

    async def has_refund(self, order_id: str) -> bool:
        """Return whether a refund was ever asked for and created for this order."""

        return await self._refunds_query.find_by_order(order_id) is not None

    async def approve(self, refund_id: UUID, approver: str) -> None:
        """Let the refund be paid. The worker sends it."""

        await self._decide(
            refund_id, RefundStatus.APPROVED, approver, next_attempt_at=datetime.now(UTC)
        )

    async def reject(self, refund_id: UUID, approver: str) -> None:
        await self._decide(refund_id, RefundStatus.REJECTED, approver)

    async def list_pending_approvals(self) -> list[PendingApprovalDTO]:
        """Return the refunds waiting for a person, the longest waiting first.

        The refund itself does not hold what it was decided from. The audit does.

        ponytail: one audit lookup per refund. Join them when the list gets long.
        """

        return [
            await self._build_pending_approval(RefundDTO.model_validate(refund))
            for refund in await self._refunds_query.find_pending_approval()
        ]

    async def list_unfinished(self) -> list[RefundDTO]:
        """Return every refund that is not yet paid or rejected, the oldest first."""

        return [
            RefundDTO.model_validate(refund)
            for refund in await self._refunds_query.find_unfinished()
        ]

    async def _rule_out(self, order: OrderDTO) -> tuple[RefundRequestDTO, str] | None:
        """Return the result and its reason when the policy need not be asked, else None."""

        needs_human = RefundRequestDTO(outcome=RefundRequestOutcome.NEEDS_HUMAN, order=order)

        if order.is_untrusted:
            return needs_human, "untrusted order"

        existing_refund = await self._refunds_query.find_by_order(order.order_id)

        if existing_refund is not None:
            return _already_requested(order, existing_refund.status), "refund exists"

        refundability = check_refundability(order.status, order.payment)

        if refundability == Refundability.NEEDS_HUMAN:
            return needs_human, "cancelled order that may have been paid"

        if refundability == Refundability.NO:
            refused = RefundRequestDTO(
                outcome=RefundRequestOutcome.REFUSED,
                order=order,
                refusal_reason=RefusalReason.NOT_DELIVERED,
            )

            return refused, RefusalReason.NOT_DELIVERED

        return None

    async def _decide_by_policy(
        self,
        order: OrderDTO,
        reason: RefundReason,
        policy: PolicyDTO,
        message_date: date,
        event_id: str,
    ) -> RefundRequestDTO:
        """Ask the judges, and create the refund unless they refuse it."""

        decision = await self._policy_check_service.check_action(
            policy_text=policy.body,
            action=PolicyAction.REFUND,
            order=order.to_order_details(),
            message_date=message_date,
            refund_reason=reason,
        )
        status = choose_first_status(decision.outcome, order.total_bdt)

        if status is None:
            return RefundRequestDTO(
                outcome=RefundRequestOutcome.REFUSED,
                order=order,
                refusal_reason=RefusalReason.POLICY,
                policy_decision=decision,
            )

        is_automatic = status == RefundStatus.APPROVED
        now = datetime.now(UTC)
        was_created = await self._refunds_repository.insert_unless_exists(
            order_id=order.order_id,
            amount_bdt=order.total_bdt,
            reason=reason,
            status=status,
            idempotency_key=build_idempotency_key(self._tenant, order.order_id),
            event_id=event_id,
            policy_version=policy.version,
            approver=_AUTOMATIC_APPROVER if is_automatic else None,
            decided_at=now if is_automatic else None,
            next_attempt_at=now if is_automatic else None,
        )

        # Another request for the same order got there while the judges were thinking.
        if not was_created:
            existing_refund = await self._refunds_query.find_by_order(order.order_id)

            return _already_requested(order, existing_refund.status, decision)

        return RefundRequestDTO(
            outcome=RefundRequestOutcome.AUTO_APPROVED
            if is_automatic
            else RefundRequestOutcome.PENDING_APPROVAL,
            order=order,
            policy_decision=decision,
        )

    async def _record_request(
        self,
        result: RefundRequestDTO,
        order: OrderDTO,
        reason: RefundReason,
        policy: PolicyDTO,
        event_id: str,
        decided_by: str,
    ) -> None:
        decision = result.policy_decision

        await self._audit_service.record_decision(
            actor_type=ActorType.MODEL if decision else ActorType.RULE,
            actor_name=name_judges(decision) if decision else "refund rule",
            decision=result.outcome,
            inputs={
                "action": PolicyAction.REFUND,
                "reason": decided_by,
                "refund_reason": reason,
                "amount_bdt": order.total_bdt,
            }
            | order.to_audit_inputs()
            | (describe_decision(decision) if decision else {}),
            event_id=event_id,
            order_id=order.order_id,
            policy_version=policy.version,
            cost_usd=decision.total_cost_usd if decision else None,
            latency_ms=decision.total_latency_ms if decision else None,
        )

    async def _decide(
        self, refund_id: UUID, new_status: RefundStatus, approver: str, **values: Any
    ) -> None:
        """Record a person's decision and commit.

        When two people click at once, the database lets one update through, and the other
        person is told that it was already decided.
        """

        refund = await self._refunds_query.find_by_id(refund_id)

        if refund is None:
            raise NotFoundError("There is no such refund")

        was_moved = await self._refunds_repository.move(
            refund_id,
            find_statuses_before(new_status),
            new_status,
            approver=approver,
            decided_at=datetime.now(UTC),
            **values,
        )

        if not was_moved:
            raise ConflictError("This refund was already decided")

        await self._audit_service.record_decision(
            actor_type=ActorType.HUMAN,
            actor_name=approver,
            decision=f"refund_{new_status}",
            inputs={"refund_id": str(refund_id), "amount_bdt": refund.amount_bdt},
            event_id=refund.event_id,
            order_id=refund.order_id,
            policy_version=refund.policy_version,
        )
        await self._session.commit()

    async def _build_pending_approval(self, refund: RefundDTO) -> PendingApprovalDTO:
        entries = await self._audit_service.list_event_entries(refund.event_id)
        request_inputs = next((entry.inputs for entry in entries if "judges" in entry.inputs), {})
        message_inputs = next((entry.inputs for entry in entries if "message" in entry.inputs), {})

        return PendingApprovalDTO(
            refund=refund,
            order=request_inputs.get("order", {}),
            judges=request_inputs.get("judges", []),
            customer_message=message_inputs.get("message"),
        )


def _already_requested(
    order: OrderDTO, status: str, decision: PolicyDecision | None = None
) -> RefundRequestDTO:
    return RefundRequestDTO(
        outcome=RefundRequestOutcome.ALREADY_REQUESTED,
        order=order,
        existing_refund_status=RefundStatus(status),
        policy_decision=decision,
    )
