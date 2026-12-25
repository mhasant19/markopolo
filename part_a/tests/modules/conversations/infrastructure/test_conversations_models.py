"""Checks what the database guarantees about messages and the actions they cause."""

import pytest
from sqlalchemy.exc import IntegrityError

from src.modules.conversations.infrastructure.conversations_models import Action
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_event


async def test_same_event_id_cannot_be_stored_twice(open_tenant_session: OpenTenantSession) -> None:
    first_session = await open_tenant_session("aurora")
    first_session.add(build_event())
    await first_session.commit()

    second_session = await open_tenant_session("aurora")
    second_session.add(build_event())

    with pytest.raises(IntegrityError, match="pk_events"):
        await second_session.commit()


async def test_message_cannot_cause_a_second_action(open_tenant_session: OpenTenantSession) -> None:
    session = await open_tenant_session("aurora")
    session.add(build_event())
    await session.flush()
    session.add(Action(event_id="e01", type="cancellation", outcome="executed"))
    await session.commit()

    session.add(Action(event_id="e01", type="refund_request", outcome="refused"))

    with pytest.raises(IntegrityError, match="uq_actions_event_id"):
        await session.commit()
