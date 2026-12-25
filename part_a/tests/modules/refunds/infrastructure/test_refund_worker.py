"""Checks that the worker reaches every tenant and survives an error."""

import io
from datetime import UTC, datetime

from fastapi import FastAPI
from sqlalchemy import select

from src.modules.refunds.infrastructure.refund_worker import RefundWorker
from src.modules.refunds.infrastructure.refunds_models import Refund
from tests.conftest import TEST_TENANT_NAMES, OpenTenantSession, read_application_log_entries
from tests.fixtures.fake_payment_provider import PAID, FakePaymentProvider
from tests.fixtures.row_builders import build_order, build_refund


async def store_approved_refunds(open_tenant_session: OpenTenantSession) -> None:
    for tenant in TEST_TENANT_NAMES:
        session = await open_tenant_session(tenant)
        session.add(build_order())
        await session.flush()
        session.add(build_refund(status="approved", next_attempt_at=datetime.now(UTC)))
        await session.commit()


async def test_one_pass_pays_the_refunds_of_every_tenant(
    application: FastAPI, open_tenant_session: OpenTenantSession
) -> None:
    await store_approved_refunds(open_tenant_session)
    provider = FakePaymentProvider(PAID, PAID, PAID)

    await RefundWorker(application.state.database_engine, provider).run_pass()

    assert [refund["tenant"] for refund in provider.sent] == list(TEST_TENANT_NAMES)

    for tenant in TEST_TENANT_NAMES:
        refund = (await (await open_tenant_session(tenant)).scalars(select(Refund))).one()
        assert refund.status == "succeeded"


async def test_error_in_a_pass_is_logged_and_not_raised(
    application: FastAPI, open_tenant_session: OpenTenantSession, log_output: io.StringIO
) -> None:
    await store_approved_refunds(open_tenant_session)
    provider_without_a_script = FakePaymentProvider()

    await RefundWorker(application.state.database_engine, provider_without_a_script).run_pass()

    [log_entry] = read_application_log_entries(log_output)
    assert (log_entry["level"], log_entry["tenant"]) == ("error", "aurora")
    assert "IndexError" in log_entry["exception"]
