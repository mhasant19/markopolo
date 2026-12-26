"""Checks the list of everything still pending, and closing a handover, as the support team does."""

import asyncio

import httpx
from fastapi import FastAPI

from src.modules.conversations.infrastructure.conversations_models import Handover
from tests.conftest import SIGNED_IN, OpenTenantSession
from tests.fixtures.row_builders import build_event

URL = "/admin/aurora/conversations/pending"
HANDOVERS_URL = "/admin/aurora/conversations/handovers"


async def test_pending_work_of_one_brand(
    application: FastAPI, open_tenant_session: OpenTenantSession
) -> None:
    session = await open_tenant_session("aurora")
    session.add_all(
        [
            build_event(event_id="unanswered"),
            build_event(event_id="answered", status="done"),
            Handover(
                event_id="answered", phone="+8801711000001", reason="asked", order_id="ORD-2001"
            ),
        ]
    )
    other_session = await open_tenant_session("bytekart")
    other_session.add(build_event(event_id="of another brand"))
    await session.commit()
    await other_session.commit()

    # The app is called without starting it, so it does not answer the open message itself.
    transport = httpx.ASGITransport(application)

    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        pending = (await client.get(URL, auth=SIGNED_IN)).json()
        refused = await client.get(URL)

    [event] = pending["unfinished_events"]
    [handover] = pending["open_handovers"]
    assert (event["event_id"], event["text"]) == ("unanswered", "hello")
    assert (handover["order_id"], handover["reason"]) == ("ORD-2001", "asked")
    assert refused.status_code == 401


async def test_handover_is_closed_by_one_of_two_people(
    application: FastAPI, open_tenant_session: OpenTenantSession
) -> None:
    session = await open_tenant_session("aurora")
    handover = Handover(event_id="e01", phone="+8801711000001", reason="asked")
    session.add(handover)
    await session.commit()
    close_url = f"{HANDOVERS_URL}/{handover.id}/close"

    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(application), base_url="http://test"
    ) as client:
        refused = await client.post(close_url)
        # The handover belongs to Aurora, so ByteKart has none with this id.
        of_another_brand = await client.post(
            close_url.replace("aurora", "bytekart"), auth=SIGNED_IN
        )
        responses = await asyncio.gather(
            *(client.post(close_url, auth=SIGNED_IN) for _ in range(2))
        )
        pending = (await client.get(URL, auth=SIGNED_IN)).json()

    assert (refused.status_code, of_another_brand.status_code) == (401, 404)
    assert sorted(response.status_code for response in responses) == [204, 409]
    assert pending["open_handovers"] == []
