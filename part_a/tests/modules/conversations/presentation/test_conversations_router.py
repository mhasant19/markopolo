"""Checks the list of everything still pending, as the support team sees it."""

import httpx
from fastapi import FastAPI

from src.modules.conversations.infrastructure.conversations_models import Handover
from tests.conftest import SIGNED_IN, OpenTenantSession
from tests.fixtures.row_builders import build_event

URL = "/admin/aurora/conversations/pending"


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
