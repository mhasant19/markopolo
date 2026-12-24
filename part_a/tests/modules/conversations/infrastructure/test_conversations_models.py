"""Checks what the database guarantees about messages and the actions they cause."""

import pytest
from sqlalchemy.exc import IntegrityError

from src.modules.conversations.infrastructure.conversations_models import Action
from tests.conftest import OpenTenantSession
from tests.fixtures.row_builders import build_event


def test_same_event_id_cannot_be_stored_twice(open_tenant_session: OpenTenantSession) -> None:
    first_session = open_tenant_session("aurora")
    first_session.add(build_event())
    first_session.commit()

    second_session = open_tenant_session("aurora")
    second_session.add(build_event())

    with pytest.raises(IntegrityError, match="pk_events"):
        second_session.commit()


def test_message_cannot_cause_a_second_action(open_tenant_session: OpenTenantSession) -> None:
    session = open_tenant_session("aurora")
    session.add(build_event())
    session.flush()
    session.add(Action(event_id="e01", type="cancellation", outcome="executed"))
    session.commit()

    session.add(Action(event_id="e01", type="refund_request", outcome="refused"))

    with pytest.raises(IntegrityError, match="uq_actions_event_id"):
        session.commit()
