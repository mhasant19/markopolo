"""Checks that a restart answers what a crash left open."""

import time

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select

from src.modules.conversations.infrastructure.conversations_models import Event
from tests.conftest import OpenTenantSession
from tests.fixtures.fake_intent_reader import FakeIntentReader
from tests.fixtures.row_builders import build_event, build_policy


async def test_start_answers_the_messages_of_every_tenant(
    application: FastAPI, open_tenant_session: OpenTenantSession
) -> None:
    for tenant in ("aurora", "bytekart"):
        session = await open_tenant_session(tenant)
        session.add_all(
            [
                build_policy(),
                # The reader does not know this text and fails, which must not stop the rest.
                build_event(event_id="e1", seq=1, text="unreadable"),
                build_event(event_id="e2", seq=2, text="hello"),
            ]
        )
        await session.commit()

    application.state.intent_reader = FakeIntentReader({"hello": {"intent": "other"}})

    with TestClient(application):
        for tenant in ("aurora", "bytekart"):
            replies = await wait_for_replies(open_tenant_session, tenant)

            assert [reply["handover"] for reply in replies] == [True, False]
            assert "We can help with" in replies[1]["reply"]


async def wait_for_replies(open_tenant_session: OpenTenantSession, tenant: str) -> list[dict]:
    session = await open_tenant_session(tenant)
    deadline = time.monotonic() + 10

    while time.monotonic() < deadline:
        events = (
            await session.scalars(
                select(Event).order_by(Event.seq).execution_options(populate_existing=True)
            )
        ).all()
        await session.commit()

        if all(event.status == "done" for event in events):
            return [event.reply for event in events]

        time.sleep(0.05)

    raise AssertionError("the messages were not answered")
