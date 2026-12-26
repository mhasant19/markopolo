"""Checks which requests create a refund, and who may decide about one."""

import asyncio
from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from sqlalchemy import select

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.orders.application.orders_service import OrdersService
from src.modules.policies.application.policies_dto import PolicyDTO
from src.modules.refunds.application.refund_requests_service import RefundRequestsService
from src.modules.refunds.application.refunds_dto import RefundRequestDTO
from src.modules.refunds.domain.refund_words import RefundReason
from src.modules.refunds.infrastructure.refunds_models import Refund
from src.shared.domain.errors import ConflictError, NotFoundError
from tests.conftest import OpenTenantSession
from tests.fixtures.fake_policy_judge import FakePolicyCheck
from tests.fixtures.order_fixtures import ORDERS
from tests.fixtures.row_builders import build_order

POLICY = PolicyDTO(
    version=7,
    effective_from=datetime(2026, 1, 1, tzinfo=UTC),
    body="# Policy",
    created_by="test",
)


class RefundDesk:
    """One stored order, with a function for each thing that is done about its refund."""

    def __init__(self, open_tenant_session: OpenTenantSession, order_name: str) -> None:
        self._open_tenant_session = open_tenant_session
        self.tenant, self.order_values = ORDERS[order_name]

    async def store_order(self) -> None:
        session = await self._open_tenant_session(self.tenant)
        session.add(build_order(**self.order_values))
        await session.commit()

    async def open_service(self, policy_check: FakePolicyCheck) -> RefundRequestsService:
        session = await self._open_tenant_session(self.tenant)
        audit_service = AuditService(session)

        return RefundRequestsService(
            session=session,
            tenant=self.tenant,
            audit_service=audit_service,
            orders_service=OrdersService(session, audit_service, policy_check.service),
            policy_check_service=policy_check.service,
        )

    async def request(
        self, policy_check: FakePolicyCheck, reason: str = "damaged", phone: str | None = None
    ) -> RefundRequestDTO:
        service = await self.open_service(policy_check)
        result = await service.request_refund(
            order_id=self.order_values["order_id"],
            phone=phone or self.order_values["phone"],
            reason=RefundReason(reason),
            policy=POLICY,
            message_date=date(2026, 12, 20),
            event_id="e01",
        )
        # The caller commits, together with the reply.
        await service._session.commit()

        return result

    async def read(self, model: type) -> list:
        session = await self._open_tenant_session(self.tenant)

        return list(await session.scalars(select(model)))


async def test_request_the_judges_cannot_settle_waits_for_approval(
    open_tenant_session: OpenTenantSession,
) -> None:
    desk = RefundDesk(open_tenant_session, "aurora_saree")
    await desk.store_order()
    second_check = FakePolicyCheck("allowed")

    first = await desk.request(FakePolicyCheck("cannot_tell"))
    second = await desk.request(second_check)

    assert first.outcome == "pending_approval"
    assert (second.outcome, second.existing_refund_status) == (
        "already_requested",
        "pending_approval",
    )
    assert not second_check.was_asked

    [refund] = await desk.read(Refund)
    assert (refund.status, refund.amount_bdt, refund.policy_version) == (
        "pending_approval",
        6800,
        7,
    )
    assert refund.idempotency_key == "refund:aurora:ORD-2001"
    assert refund.next_attempt_at is None

    [first_entry, second_entry] = await desk.read(AuditEntry)
    assert (first_entry.actor_type, second_entry.actor_type) == ("model", "rule")
    assert first_entry.inputs["amount_bdt"] == 6800
    assert first_entry.inputs["refund_reason"] == "damaged"
    assert len(first_entry.inputs["judges"]) == 2


@pytest.mark.parametrize(
    ("order_name", "expected_outcome", "expected_reason"),
    [
        ("negative_total", "needs_human", None),
        ("unknown_status", "needs_human", None),
        ("bytekart_cancelled_card", "needs_human", None),
        ("greenleaf_placed_cod", "refused", "not delivered"),
        ("bytekart_shipped", "refused", "not delivered"),
    ],
)
async def test_rules_decide_without_asking_the_judges(
    open_tenant_session: OpenTenantSession,
    order_name: str,
    expected_outcome: str,
    expected_reason: str | None,
) -> None:
    desk = RefundDesk(open_tenant_session, order_name)
    await desk.store_order()
    policy_check = FakePolicyCheck("allowed")

    result = await desk.request(policy_check)

    assert (result.outcome, result.refusal_reason) == (expected_outcome, expected_reason)
    assert not policy_check.was_asked
    assert await desk.read(Refund) == []

    [entry] = await desk.read(AuditEntry)
    assert (entry.actor_type, entry.decision, entry.policy_version) == (
        "rule",
        expected_outcome,
        7,
    )


@pytest.mark.parametrize(
    ("order_name", "judges", "expected_outcome", "expected_status"),
    [
        ("greenleaf_delivered_rice", ("refused", "refused"), "refused", None),
        ("aurora_kurti", ("allowed", "allowed"), "auto_approved", "approved"),
        ("aurora_saree", ("allowed", "allowed"), "pending_approval", "pending_approval"),
        ("aurora_kurti", ("allowed", "cannot_tell"), "pending_approval", "pending_approval"),
        ("aurora_kurti", ("not_covered", "not_covered"), "pending_approval", "pending_approval"),
    ],
)
async def test_judges_and_the_amount_decide(
    open_tenant_session: OpenTenantSession,
    order_name: str,
    judges: tuple[str, str],
    expected_outcome: str,
    expected_status: str | None,
) -> None:
    desk = RefundDesk(open_tenant_session, order_name)
    await desk.store_order()

    result = await desk.request(FakePolicyCheck(*judges))

    refunds = await desk.read(Refund)
    assert result.outcome == expected_outcome
    assert [refund.status for refund in refunds] == ([expected_status] if expected_status else [])

    if expected_outcome == "auto_approved":
        assert refunds[0].approver == "under-limit rule"
        assert refunds[0].next_attempt_at is not None


async def test_order_of_another_customer_is_not_found(
    open_tenant_session: OpenTenantSession,
) -> None:
    desk = RefundDesk(open_tenant_session, "aurora_saree")
    await desk.store_order()

    result = await desk.request(FakePolicyCheck("allowed"), phone="+8801711000002")

    assert (result.outcome, result.order) == ("not_found", None)
    assert await desk.read(Refund) == []


async def test_only_one_of_two_approvers_gets_through(
    open_tenant_session: OpenTenantSession,
) -> None:
    desk = RefundDesk(open_tenant_session, "aurora_saree")
    await desk.store_order()
    policy_check = FakePolicyCheck("cannot_tell")
    await desk.request(policy_check)
    [refund] = await desk.read(Refund)
    first_service = await desk.open_service(policy_check)
    second_service = await desk.open_service(policy_check)

    results = await asyncio.gather(
        first_service.approve(refund.id, "Rahim"),
        second_service.approve(refund.id, "Karim"),
        return_exceptions=True,
    )

    assert sorted(type(result).__name__ for result in results) == ["ConflictError", "NoneType"]

    [refund] = await desk.read(Refund)
    entries = [entry for entry in await desk.read(AuditEntry) if entry.actor_type == "human"]
    assert refund.status == "approved"
    assert refund.next_attempt_at is not None
    assert [(entry.actor_name, entry.decision) for entry in entries] == [
        (refund.approver, "refund_approved")
    ]


async def test_rejected_refund_cannot_be_approved(open_tenant_session: OpenTenantSession) -> None:
    desk = RefundDesk(open_tenant_session, "aurora_saree")
    await desk.store_order()
    await desk.request(FakePolicyCheck("cannot_tell"))
    [refund] = await desk.read(Refund)
    service = await desk.open_service(FakePolicyCheck("allowed"))

    await service.reject(refund.id, "Rahim")

    with pytest.raises(ConflictError):
        await service.approve(refund.id, "Karim")

    with pytest.raises(NotFoundError):
        await service.approve(uuid4(), "Karim")


async def test_pending_approval_shows_what_it_was_decided_from(
    open_tenant_session: OpenTenantSession,
) -> None:
    desk = RefundDesk(open_tenant_session, "aurora_saree")
    await desk.store_order()
    await desk.request(FakePolicyCheck("cannot_tell"))

    [approval] = await (
        await desk.open_service(FakePolicyCheck("allowed"))
    ).list_pending_approvals()

    assert approval.refund.amount_bdt == 6800
    assert (approval.order["item"], approval.order["status"]) == ("Jamdani saree", "delivered")
    assert [judge["verdict"] for judge in approval.judges] == ["cannot_tell", "cannot_tell"]
    assert approval.customer_message is None
