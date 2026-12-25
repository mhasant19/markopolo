"""Checks that an approved refund is paid once, whatever the provider does."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import select, update

from src.modules.audit.application.audit_service import AuditService
from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.refunds.application.refund_payments_service import RefundPaymentsService
from src.modules.refunds.infrastructure.refunds_models import Refund
from tests.conftest import OpenTenantSession
from tests.fixtures.fake_payment_provider import (
    NOT_PAID,
    PAID,
    REJECTED,
    UNKNOWN,
    FakePaymentProvider,
)
from tests.fixtures.row_builders import build_order, build_refund


@pytest.fixture(autouse=True)
async def approved_refund(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    session.add(build_order())
    await session.flush()
    session.add(build_refund(status="approved", next_attempt_at=datetime.now(UTC)))
    await session.commit()


async def run_pass(open_tenant_session: OpenTenantSession, provider: FakePaymentProvider) -> int:
    """Make the refund due if it is waiting, then do one pass."""

    session = await open_tenant_session("aurora")
    await session.execute(update(Refund).values(next_attempt_at=datetime.now(UTC)))
    await session.commit()

    return await RefundPaymentsService(
        session=session,
        tenant="aurora",
        audit_service=AuditService(session),
        payment_provider=provider,
    ).send_due_refunds()


async def read_refund(open_tenant_session: OpenTenantSession) -> Refund:
    return (await (await open_tenant_session("aurora")).scalars(select(Refund))).one()


async def read_decisions(open_tenant_session: OpenTenantSession) -> list[tuple[str, str]]:
    entries = await (await open_tenant_session("aurora")).scalars(select(AuditEntry))

    return [(entry.actor_name, entry.decision) for entry in entries]


async def test_paid_refund_is_finished(open_tenant_session: OpenTenantSession) -> None:
    provider = FakePaymentProvider(PAID)

    assert await run_pass(open_tenant_session, provider) == 1
    assert await run_pass(open_tenant_session, provider) == 0

    refund = await read_refund(open_tenant_session)
    assert (refund.status, refund.provider_refund_id) == ("succeeded", "provider-1")
    assert provider.sent == [
        {
            "tenant": "aurora",
            "order_id": "ORD-2001",
            "amount_bdt": 6800,
            "idempotency_key": "refund:aurora:ORD-2001",
        }
    ]
    assert await read_decisions(open_tenant_session) == [("refund worker", "refund_succeeded")]


async def test_failed_attempts_are_repeated(open_tenant_session: OpenTenantSession) -> None:
    provider = FakePaymentProvider(NOT_PAID, NOT_PAID, NOT_PAID, PAID)

    await run_pass(open_tenant_session, provider)
    refund = await read_refund(open_tenant_session)
    assert (refund.status, refund.attempts, refund.last_error) == ("sending", 1, "status 500")
    assert refund.next_attempt_at > datetime.now(UTC)

    for _ in range(3):
        await run_pass(open_tenant_session, provider)

    refund = await read_refund(open_tenant_session)
    assert (refund.status, refund.attempts, refund.last_error) == ("succeeded", 4, None)


async def test_unclear_answer_is_settled_by_asking_the_provider(
    open_tenant_session: OpenTenantSession,
) -> None:
    provider = FakePaymentProvider(UNKNOWN)
    await run_pass(open_tenant_session, provider)
    provider.holds_refund = True

    await run_pass(open_tenant_session, provider)

    assert (await read_refund(open_tenant_session)).status == "succeeded"
    assert len(provider.sent) == 1


async def test_nothing_is_sent_when_the_provider_cannot_say_what_it_holds(
    open_tenant_session: OpenTenantSession,
) -> None:
    provider = FakePaymentProvider()
    provider.lookup_result = UNKNOWN

    await run_pass(open_tenant_session, provider)

    refund = await read_refund(open_tenant_session)
    assert (refund.status, refund.last_error) == ("sending", "timeout")
    assert provider.sent == []


async def test_rejected_refund_goes_to_a_human(open_tenant_session: OpenTenantSession) -> None:
    await run_pass(open_tenant_session, FakePaymentProvider(REJECTED))

    refund = await read_refund(open_tenant_session)
    assert (refund.status, refund.last_error) == ("needs_human", "status 400")
    assert await read_decisions(open_tenant_session) == [("refund worker", "refund_needs_human")]


@pytest.mark.parametrize(
    ("last_attempt_paid", "expected_status"), [(False, "needs_human"), (True, "succeeded")]
)
async def test_provider_is_asked_once_more_after_the_last_attempt(
    open_tenant_session: OpenTenantSession, last_attempt_paid: bool, expected_status: str
) -> None:
    """A human must not pay by hand what the last attempt had already paid."""

    provider = FakePaymentProvider(*[NOT_PAID] * 7, UNKNOWN)

    for _ in range(8):
        await run_pass(open_tenant_session, provider)

    provider.holds_refund = last_attempt_paid
    await run_pass(open_tenant_session, provider)

    refund = await read_refund(open_tenant_session)
    assert (refund.status, refund.attempts) == (expected_status, 8)
    assert len(provider.sent) == 8
