"""Checks when an order changes, when it does not, and what is recorded about it."""

from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.orders.application.orders_dto import OrderChangeDTO
from src.modules.orders.application.orders_service import OrdersService
from src.modules.orders.infrastructure.orders_models import Order
from src.modules.policies.application.policies_dto import PolicyDTO
from src.shared.domain.errors import InvalidRequestError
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


class Shop:
    """One stored order, with a function for each request about it."""

    def __init__(self, open_tenant_session: OpenTenantSession, order_name: str) -> None:
        self._open_tenant_session = open_tenant_session
        self.tenant, self.order_values = ORDERS[order_name]

    async def store_order(self, **changed_values: object) -> None:
        self.order_values = self.order_values | changed_values
        session = await self._open_tenant_session(self.tenant)
        session.add(build_order(**self.order_values))
        await session.commit()

    async def ask(
        self, request: str, policy_check: FakePolicyCheck, phone: str | None = None
    ) -> OrderChangeDTO:
        session = await self._open_tenant_session(self.tenant)
        service = OrdersService(session, AuditService(session), policy_check.service)
        arguments = {
            "order_id": self.order_values["order_id"],
            "phone": phone or self.order_values["phone"],
            "policy": POLICY,
            "message_date": date(2026, 12, 20),
            "event_id": "e01",
        }

        if request == "cancel":
            result = await service.cancel_order(**arguments)
        else:
            result = await service.change_address(**arguments, new_address=" House 7, Banani ")

        await session.commit()

        return result

    async def read_order(self) -> Order:
        session = await self._open_tenant_session(self.tenant)

        return await session.get(Order, self.order_values["order_id"])

    async def read_audit(self) -> list[AuditEntry]:
        session = await self._open_tenant_session(self.tenant)
        statement = select(AuditEntry).order_by(AuditEntry.occurred_at)

        return list(await session.scalars(statement))


@pytest.mark.parametrize(
    ("order_name", "judges", "expected_outcome", "expected_status"),
    [
        ("bytekart_shipped", ("refused", "refused"), "refused", "shipped"),
        ("bytekart_placed", ("allowed", "allowed"), "executed", "cancelled"),
        ("aurora_placed_cod", ("not_covered", "not_covered"), "executed", "cancelled"),
        ("bytekart_placed", ("allowed", "refused"), "needs_human", "placed"),
        ("bytekart_placed", ("unavailable", "unavailable"), "needs_human", "placed"),
    ],
)
async def test_judges_decide_about_cancelling(
    open_tenant_session: OpenTenantSession,
    order_name: str,
    judges: tuple[str, str],
    expected_outcome: str,
    expected_status: str,
) -> None:
    shop = Shop(open_tenant_session, order_name)
    await shop.store_order()

    result = await shop.ask("cancel", FakePolicyCheck(*judges))

    assert result.outcome == expected_outcome
    assert (await shop.read_order()).status == expected_status

    [entry] = await shop.read_audit()
    assert (entry.actor_type, entry.decision) == ("model", expected_outcome)
    assert entry.actor_name == "model-1 + model-2, judge prompt v1"
    assert (entry.policy_version, entry.event_id) == (7, "e01")
    assert entry.latency_ms == 20
    assert entry.inputs["status_seen"] == shop.order_values["status"]
    # The phone and the address must not be here: the judges see exactly this.
    assert set(entry.inputs["order"]) == {
        "item",
        "quantity",
        "total_bdt",
        "order_date",
        "status",
        "payment",
    }
    assert entry.inputs["policy_was_silent"] is (judges[0] == "not_covered")
    assert len(entry.inputs["judges"]) == 2


@pytest.mark.parametrize(
    ("request_name", "order_name", "changed_values", "expected_outcome"),
    [
        ("cancel", "aurora_kurti", {}, "refused"),
        ("cancel", "bytekart_cancelled_card", {}, "already_done"),
        ("cancel", "bytekart_cancelled_card", {"total_bdt": -1}, "needs_human"),
        ("cancel", "unknown_status", {}, "needs_human"),
        ("cancel", "negative_total", {}, "needs_human"),
        ("change address", "greenleaf_delivered_honey", {}, "refused"),
        ("change address", "bytekart_cancelled_card", {}, "refused"),
        ("change address", "unknown_status", {}, "needs_human"),
        ("change address", "zero_total", {}, "needs_human"),
    ],
)
async def test_rules_decide_without_asking_the_judges(
    open_tenant_session: OpenTenantSession,
    request_name: str,
    order_name: str,
    changed_values: dict,
    expected_outcome: str,
) -> None:
    shop = Shop(open_tenant_session, order_name)
    await shop.store_order(**changed_values)
    policy_check = FakePolicyCheck("allowed")

    result = await shop.ask(request_name, policy_check)

    assert result.outcome == expected_outcome
    assert not policy_check.was_asked

    order = await shop.read_order()
    assert (order.status, order.address) == (shop.order_values["status"], None)

    [entry] = await shop.read_audit()
    assert (entry.actor_type, entry.decision) == ("rule", expected_outcome)
    assert entry.policy_version == 7


async def test_second_cancellation_is_already_done(open_tenant_session: OpenTenantSession) -> None:
    shop = Shop(open_tenant_session, "bytekart_placed")
    await shop.store_order()
    second_check = FakePolicyCheck("allowed")

    first = await shop.ask("cancel", FakePolicyCheck("allowed"))
    second = await shop.ask("cancel", second_check)

    assert [first.outcome, second.outcome] == ["executed", "already_done"]
    assert not second_check.was_asked


async def test_silent_policy_allows_a_new_address(open_tenant_session: OpenTenantSession) -> None:
    shop = Shop(open_tenant_session, "greenleaf_placed_cod")
    await shop.store_order()

    result = await shop.ask("change address", FakePolicyCheck("not_covered"))

    assert result.outcome == "executed"
    assert (await shop.read_order()).address == "House 7, Banani"


async def test_order_of_another_customer_is_not_found(
    open_tenant_session: OpenTenantSession,
) -> None:
    shop = Shop(open_tenant_session, "bytekart_placed")
    await shop.store_order()

    result = await shop.ask("cancel", FakePolicyCheck("allowed"), phone="+8801711000001")

    assert (result.outcome, result.order) == ("not_found", None)
    assert (await shop.read_order()).status == "placed"
    assert await shop.read_audit() == []


async def test_order_that_changes_while_the_judges_think_is_left_alone(
    open_tenant_session: OpenTenantSession,
) -> None:
    shop = Shop(open_tenant_session, "bytekart_placed")
    await shop.store_order()
    policy_check = FakePolicyCheck("allowed")
    answer_at_once = policy_check.judge_1.judge

    async def ship_the_order_first(question):
        session = await open_tenant_session("bytekart")
        (await session.get(Order, "ORD-9001")).status = "shipped"
        await session.commit()

        return await answer_at_once(question)

    policy_check.judge_1.judge = ship_the_order_first

    result = await shop.ask("cancel", policy_check)

    assert result.outcome == "needs_human"
    assert (await shop.read_order()).status == "shipped"


@pytest.mark.parametrize("new_address", ["", "  ", "x" * 301])
async def test_impossible_address_is_refused(
    open_tenant_session: OpenTenantSession, new_address: str
) -> None:
    session = await open_tenant_session("aurora")
    service = OrdersService(session, AuditService(session), FakePolicyCheck("allowed").service)

    with pytest.raises(InvalidRequestError):
        await service.change_address(
            order_id="ORD-2001",
            phone="+8801711000001",
            new_address=new_address,
            policy=POLICY,
            message_date=date(2026, 12, 20),
            event_id="e01",
        )


async def test_listed_orders_say_whether_they_are_untrusted(
    open_tenant_session: OpenTenantSession,
) -> None:
    session = await open_tenant_session("aurora")
    session.add_all([build_order(), build_order(order_id="ORD-1", total_bdt=0)])
    await session.commit()
    service = OrdersService(session, AuditService(session), FakePolicyCheck("allowed").service)

    orders = await service.list_orders("+8801711000001")

    assert {order.order_id: order.is_untrusted for order in orders} == {
        "ORD-2001": False,
        "ORD-1": True,
    }
