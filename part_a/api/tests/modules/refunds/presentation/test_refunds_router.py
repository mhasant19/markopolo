"""Checks the refund endpoints as an approver uses them."""

import asyncio
from uuid import UUID

import httpx
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.refunds.infrastructure.refund_worker import RefundWorker
from tests.conftest import SIGNED_IN, TEST_WEBHOOK_KEY, OpenTenantSession
from tests.fixtures.row_builders import build_order, build_refund

URL = "/admin/aurora/refunds"


@pytest.fixture
async def refund_id(open_tenant_session: OpenTenantSession) -> UUID:
    """The id of one refund that waits for approval."""

    session = await open_tenant_session("aurora")
    session.add(build_order())
    await session.flush()
    refund = build_refund()
    session.add(refund)
    await session.commit()

    return refund.id


async def test_waiting_refund_is_listed(client: TestClient, refund_id: UUID) -> None:
    response = client.get(f"{URL}/approvals", auth=SIGNED_IN)

    assert response.status_code == 200

    [approval] = response.json()
    assert approval.keys() == {"refund", "order", "judges", "customer_message"}
    assert approval["refund"]["id"] == str(refund_id)
    assert approval["refund"]["order_id"] == "ORD-2001"
    assert approval["refund"]["status"] == "pending_approval"


async def test_approved_refund_is_paid_by_the_worker(application: FastAPI, refund_id: UUID) -> None:
    # The app is called without starting it, so its own worker does not run in between.
    transport = httpx.ASGITransport(application)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        approval = await client.post(f"{URL}/{refund_id}/approve", auth=SIGNED_IN)
        before = await client.get(f"{URL}/unfinished", auth=SIGNED_IN)
        await RefundWorker(
            application.state.database_engine, application.state.payment_provider
        ).run_pass()
        after = await client.get(f"{URL}/unfinished", auth=SIGNED_IN)

    assert approval.status_code == 204
    assert [refund["status"] for refund in before.json()] == ["approved"]
    assert after.json() == []


async def test_two_approvers_at_the_same_moment(
    application: FastAPI, refund_id: UUID, open_tenant_session: OpenTenantSession
) -> None:
    transport = httpx.ASGITransport(application)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        responses = await asyncio.gather(
            *(client.post(f"{URL}/{refund_id}/approve", auth=SIGNED_IN) for _ in range(2))
        )

    assert sorted(response.status_code for response in responses) == [204, 409]

    entries = await (await open_tenant_session("aurora")).scalars(select(AuditEntry))
    assert [(entry.actor_name, entry.decision) for entry in entries] == [
        ("Rahim", "refund_approved")
    ]


async def test_rejected_refund_leaves_the_list(client: TestClient, refund_id: UUID) -> None:
    response = client.post(f"{URL}/{refund_id}/reject", auth=SIGNED_IN)

    assert response.status_code == 204
    assert client.get(f"{URL}/approvals", auth=SIGNED_IN).json() == []


@pytest.mark.parametrize("credentials", [None, ("Rahim", TEST_WEBHOOK_KEY)])
async def test_refunds_need_the_admin_password(
    client: TestClient, refund_id: UUID, credentials: tuple[str, str] | None
) -> None:
    for method, path in (
        ("GET", "approvals"),
        ("GET", "unfinished"),
        ("POST", f"{refund_id}/approve"),
        ("POST", f"{refund_id}/reject"),
    ):
        assert client.request(method, f"{URL}/{path}", auth=credentials).status_code == 401
