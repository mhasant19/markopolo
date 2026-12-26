"""Checks every row of the decision table, on real orders, services and policies.

The intents and the judges are scripted, because both come from models.
"""

from datetime import UTC, date, datetime
from typing import Any

import pytest
from sqlalchemy import select

from src.modules.agent.application.intent import Intent, check_intent
from src.modules.audit.application.audit_service import AuditService
from src.modules.conversations.application.message_decision import (
    MessageDecision,
    MessageSituation,
)
from src.modules.conversations.application.message_decision_service import (
    MessageDecisionService,
)
from src.modules.orders.application.orders_service import OrdersService
from src.modules.orders.infrastructure.orders_models import Order
from src.modules.policies.application.policies_dto import PolicyDTO
from src.modules.refunds.application.refund_requests_service import RefundRequestsService
from src.modules.refunds.infrastructure.refunds_models import Refund
from tests.conftest import OpenTenantSession
from tests.fixtures.fake_policy_judge import FakePolicyCheck
from tests.fixtures.order_fixtures import ORDERS
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.row_builders import build_order


class MessageDesk:
    """One customer with one stored order, whose messages are decided about."""

    def __init__(self, open_tenant_session: OpenTenantSession, order_name: str) -> None:
        self._open_tenant_session = open_tenant_session
        self.tenant, self.order_values = ORDERS[order_name]
        self.judges = FakePolicyCheck("allowed")

    async def store_order(self) -> None:
        self.session = await self._open_tenant_session(self.tenant)
        self.session.add(build_order(**self.order_values))
        await self.session.commit()

    async def decide(
        self, intent: str, seq: int = 1, next_seq: int = 1, newest: str | None = None, **values: Any
    ) -> MessageDecision:
        audit_service = AuditService(self.session)
        orders_service = OrdersService(self.session, audit_service, self.judges.service)
        orders = await orders_service.list_orders(self.order_values["phone"])
        proposed = Intent.model_validate({"language": "english", "intent": intent} | values)
        policy_values = POLICY_VERSIONS[self.tenant, 2 if self.tenant == "aurora" else 1]

        return await MessageDecisionService(
            orders_service,
            RefundRequestsService(
                session=self.session,
                tenant=self.tenant,
                audit_service=audit_service,
                orders_service=orders_service,
                policy_check_service=self.judges.service,
            ),
        ).decide(
            MessageSituation(
                event_id="e01",
                phone=self.order_values["phone"],
                seq=seq,
                next_seq=next_seq,
                # Already the next day in Bangladesh.
                sent_at=datetime(2026, 12, 20, 20, tzinfo=UTC),
                checked_intent=check_intent(proposed, [order.order_id for order in orders]),
                policy=PolicyDTO(**policy_values, created_by="test"),
                orders=orders,
                newest_change_outcome=newest,
            )
        )

    async def read_order(self) -> Order:
        return await self.session.scalar(select(Order).execution_options(populate_existing=True))


@pytest.fixture
async def open_desk(open_tenant_session: OpenTenantSession) -> Any:
    async def open_it(order_name: str, judges: str = "allowed") -> MessageDesk:
        desk = MessageDesk(open_tenant_session, order_name)
        desk.judges = FakePolicyCheck(judges)
        await desk.store_order()

        return desk

    return open_it


@pytest.mark.parametrize(
    ("order_name", "judges", "intent", "values", "template", "outcome", "needs_human"),
    [
        # Order lookups.
        (
            "bytekart_shipped",
            "allowed",
            "order_lookup",
            {"order_id": "ORD-2001"},
            "order_status",
            "executed",
            False,
        ),  # noqa: E501
        ("bytekart_shipped", "allowed", "order_lookup", {}, "order_list", "executed", False),
        (
            "bytekart_shipped",
            "allowed",
            "order_lookup",
            {"order_id": "ORD-1"},
            "order_not_found",
            "not_found",
            False,
        ),  # noqa: E501
        (
            "unknown_status",
            "allowed",
            "order_lookup",
            {"order_id": "ORD-9009"},
            "needs_human",
            "needs_human",
            True,
        ),  # noqa: E501
        # Cancellations.
        (
            "bytekart_placed",
            "allowed",
            "cancellation",
            {"order_id": "ORD-9001"},
            "cancel_done",
            "executed",
            False,
        ),  # noqa: E501
        (
            "bytekart_shipped",
            "refused",
            "cancellation",
            {"order_id": "ORD-2001"},
            "cancel_refused",
            "refused",
            False,
        ),  # noqa: E501
        (
            "bytekart_cancelled_card",
            "allowed",
            "cancellation",
            {"order_id": "ORD-9008"},
            "already_cancelled",
            "already_done",
            False,
        ),  # noqa: E501
        (
            "greenleaf_placed_card",
            "cannot_tell",
            "cancellation",
            {"order_id": "ORD-9004"},
            "needs_human",
            "needs_human",
            True,
        ),  # noqa: E501
        (
            "unknown_status",
            "allowed",
            "cancellation",
            {"order_id": "ORD-9009"},
            "needs_human",
            "needs_human",
            True,
        ),  # noqa: E501
        (
            "bytekart_placed",
            "allowed",
            "cancellation",
            {"order_id": "ORD-1"},
            "order_not_found",
            "not_found",
            False,
        ),  # noqa: E501
        ("bytekart_placed", "allowed", "cancellation", {}, "which_order", None, False),
        # Address changes.
        (
            "bytekart_packed",
            "allowed",
            "address_change",
            {"order_id": "ORD-9002", "new_address": "House 7"},
            "address_changed",
            "executed",
            False,
        ),  # noqa: E501
        (
            "bytekart_shipped",
            "refused",
            "address_change",
            {"order_id": "ORD-2001", "new_address": "House 7"},
            "address_refused",
            "refused",
            False,
        ),  # noqa: E501
        (
            "bytekart_packed",
            "allowed",
            "address_change",
            {"order_id": "ORD-9002"},
            "address_missing",
            None,
            False,
        ),  # noqa: E501
        (
            "bytekart_packed",
            "allowed",
            "address_change",
            {"order_id": "ORD-9002", "new_address": "x" * 301},
            "address_missing",
            None,
            False,
        ),  # noqa: E501
        (
            "bytekart_packed",
            "allowed",
            "address_change",
            {"new_address": "House 7"},
            "which_order",
            None,
            False,
        ),  # noqa: E501
        # Refunds.
        (
            "aurora_saree",
            "cannot_tell",
            "refund_request",
            {"order_id": "ORD-2001"},
            "refund_pending_approval",
            "pending_approval",
            False,
        ),  # noqa: E501
        (
            "aurora_kurti",
            "allowed",
            "refund_request",
            {"order_id": "ORD-2002"},
            "refund_auto_approved",
            "auto_approved",
            False,
        ),  # noqa: E501
        (
            "greenleaf_delivered_rice",
            "refused",
            "refund_request",
            {"order_id": "ORD-9005"},
            "refund_refused",
            "refused",
            False,
        ),  # noqa: E501
        (
            "greenleaf_placed_cod",
            "allowed",
            "refund_request",
            {"order_id": "ORD-2003"},
            "refund_not_delivered",
            "refused",
            False,
        ),  # noqa: E501
        (
            "negative_total",
            "allowed",
            "refund_request",
            {"order_id": "ORD-9010"},
            "needs_human",
            "needs_human",
            True,
        ),  # noqa: E501
        ("aurora_saree", "allowed", "refund_request", {}, "which_order", None, False),
        # The rest.
        (
            "bytekart_placed",
            "allowed",
            "policy_question",
            {"policy_answer": "Return it within 7 days."},
            None,
            None,
            False,
        ),  # noqa: E501
        (
            "bytekart_placed",
            "allowed",
            "policy_question",
            {"policy_answer": "It has a 2 year warranty."},
            "needs_human",
            None,
            True,
        ),  # noqa: E501
        ("bytekart_placed", "allowed", "policy_question", {}, "needs_human", None, True),
        ("bytekart_placed", "allowed", "handover", {}, "handover_opened", "opened", True),
        (
            "bytekart_placed",
            "allowed",
            "handover",
            {"order_id": "ORD-1"},
            "handover_opened",
            "opened",
            True,
        ),  # noqa: E501
        ("bytekart_placed", "allowed", "other", {}, "other_help", None, False),
    ],
)
async def test_decision_table(
    open_desk: Any,
    order_name: str,
    judges: str,
    intent: str,
    values: dict[str, str],
    template: str | None,
    outcome: str | None,
    needs_human: bool,
) -> None:
    desk = await open_desk(order_name, judges)

    decision = await desk.decide(intent, **values)

    assert decision.template == template
    assert (decision.action.outcome if decision.action else None) == outcome
    assert (decision.handover_reason is not None) is needs_human

    if decision.action:
        assert (decision.action.type, decision.action.order_id) == (intent, values.get("order_id"))


async def test_late_request_is_not_carried_out(open_desk: Any) -> None:
    desk = await open_desk("bytekart_placed")

    decision = await desk.decide("cancellation", seq=1, next_seq=3, order_id="ORD-9001")

    assert (decision.template, decision.action.outcome) == ("late_message", "skipped_late")
    assert decision.handover_reason is not None
    assert (await desk.read_order()).status == "placed"


async def test_changes_reach_the_order(open_desk: Any) -> None:
    desk = await open_desk("bytekart_placed")

    changed = await desk.decide("address_change", order_id="ORD-9001", new_address="House 7")
    await desk.decide("cancellation", order_id="ORD-9001")

    order = await desk.read_order()
    assert (order.address, order.status) == ("House 7", "cancelled")
    assert changed.action_arguments == {"new_address": "House 7"}
    # 20:00 UTC on the 20th is the 21st in Bangladesh.
    assert desk.judges.judge_1.questions_asked[0].message_date == date(2026, 12, 21)


async def test_untrusted_order_is_not_described_in_a_list(open_desk: Any) -> None:
    desk = await open_desk("negative_total")

    decision = await desk.decide("order_lookup")

    assert "ORD-9010 (Cotton kurti): we are checking this order" in decision.reply
    assert "13" not in decision.reply
    assert decision.handover_reason is None


async def test_status_reply_mentions_an_earlier_refund(open_desk: Any) -> None:
    desk = await open_desk("aurora_saree", "cannot_tell")
    await desk.decide("refund_request", order_id="ORD-2001", refund_reason="damaged")

    decision = await desk.decide("order_lookup", order_id="ORD-2001")

    assert "is delivered" in decision.reply
    assert "already have a refund request" in decision.reply
    assert (await desk.session.scalar(select(Refund))).reason == "damaged"


@pytest.mark.parametrize(
    ("policy_answer", "is_added"),
    [("A photo is required.", True), ("The money comes in 30 days.", False)],
)
async def test_only_a_safe_policy_answer_is_added(
    open_desk: Any, policy_answer: str, is_added: bool
) -> None:
    desk = await open_desk("aurora_saree", "cannot_tell")

    decision = await desk.decide("refund_request", order_id="ORD-2001", policy_answer=policy_answer)

    assert "waiting for approval" in decision.reply
    assert (policy_answer in decision.reply) is is_added


@pytest.mark.parametrize(
    ("newest", "needs_human"),
    [("executed", True), ("pending_approval", True), ("refused", False), (None, False)],
)
async def test_taking_back_a_request(open_desk: Any, newest: str | None, needs_human: bool) -> None:
    desk = await open_desk("bytekart_placed")

    only_taken_back = await desk.decide("other", newest=newest, withdraws_previous_request=True)
    with_a_new_request = await desk.decide(
        "address_change",
        newest=newest,
        withdraws_previous_request=True,
        order_id="ORD-9001",
        new_address="House 7",
    )

    assert (only_taken_back.handover_reason is not None) is needs_human
    assert (only_taken_back.template == "handover_opened") is needs_human
    assert (with_a_new_request.handover_reason is not None) is needs_human
    assert "is changed." in with_a_new_request.reply
    assert ("A team member will reply" in with_a_new_request.reply) is needs_human
