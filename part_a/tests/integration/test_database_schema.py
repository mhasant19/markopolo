"""Checks the guarantees that the database itself must give, whatever the code above it does."""

import re
from collections.abc import Callable
from datetime import UTC, date, datetime

import pytest
from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import CheckConstraint, Engine, delete, inspect, select, text, update
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

from src.bootstrap.orm_models import all_tables_metadata
from src.modules.audit.infrastructure.audit_models import AuditEntry
from src.modules.conversations.infrastructure.conversations_models import Action, Event
from src.modules.orders.infrastructure.orders_models import Order
from src.modules.policies.infrastructure.policies_models import Policy
from src.modules.refunds.infrastructure.refunds_models import Refund
from src.shared.infrastructure.persistence.tenant_schemas_query import read_tenant_names

OpenTenantSession = Callable[[str], Session]
AddTenant = Callable[[str], None]


def build_order() -> Order:
    return Order(
        order_id="ORD-2001",
        phone="+8801711000001",
        item="Jamdani saree",
        item_type="saree",
        qty=1,
        total_bdt=6800,
        order_date=date(2026, 12, 12),
        status="delivered",
        payment="bkash",
    )


def build_event() -> Event:
    return Event(
        event_id="e01",
        phone="+8801711000001",
        seq=1,
        sent_at=datetime(2026, 12, 20, tzinfo=UTC),
        text="hello",
        status="received",
    )


def build_refund(idempotency_key: str) -> Refund:
    return Refund(
        order_id="ORD-2001",
        amount_bdt=6800,
        reason="damaged",
        status="pending_approval",
        idempotency_key=idempotency_key,
        event_id="e01",
        policy_version=2,
    )


def build_audit_entry() -> AuditEntry:
    return AuditEntry(actor_type="rule", actor_name="refund", inputs={}, decision="refused")


def build_policy() -> Policy:
    return Policy(
        version=1,
        effective_from=datetime(2026, 3, 1, tzinfo=UTC),
        body="# Policy",
        rules={},
        created_by="test",
    )


def test_same_event_id_cannot_be_stored_twice(open_tenant_session: OpenTenantSession) -> None:
    first_session = open_tenant_session("aurora")
    first_session.add(build_event())
    first_session.commit()

    second_session = open_tenant_session("aurora")
    second_session.add(build_event())

    with pytest.raises(IntegrityError, match="pk_events"):
        second_session.commit()


def test_order_cannot_have_a_second_refund(open_tenant_session: OpenTenantSession) -> None:
    session = open_tenant_session("aurora")
    session.add(build_order())
    session.flush()
    session.add(build_refund("first"))
    session.commit()

    # A different key, so that only the order id can be what stops it.
    session.add(build_refund("second"))

    with pytest.raises(IntegrityError, match="uq_refunds_order_id"):
        session.commit()


def test_message_cannot_cause_a_second_action(open_tenant_session: OpenTenantSession) -> None:
    session = open_tenant_session("aurora")
    session.add(build_event())
    session.flush()
    session.add(Action(event_id="e01", type="cancellation", outcome="executed"))
    session.commit()

    session.add(Action(event_id="e01", type="refund_request", outcome="refused"))

    with pytest.raises(IntegrityError, match="uq_actions_event_id"):
        session.commit()


@pytest.mark.parametrize(
    ("build_row", "forbidden_statement"),
    [
        (build_audit_entry, update(AuditEntry).values(decision="executed")),
        (build_audit_entry, delete(AuditEntry)),
        (build_policy, update(Policy).values(body="changed")),
        (build_policy, delete(Policy)),
    ],
    ids=["update audit", "delete audit", "update policy", "delete policy"],
)
def test_append_only_rows_cannot_be_changed(
    open_tenant_session: OpenTenantSession, tenant: str, build_row, forbidden_statement
) -> None:
    session = open_tenant_session(tenant)
    session.add(build_row())
    session.commit()

    with pytest.raises(DBAPIError, match="is append-only"):
        session.execute(forbidden_statement)


def test_two_tenants_can_have_the_same_order_id(open_tenant_session: OpenTenantSession) -> None:
    for tenant in ("aurora", "bytekart"):
        session = open_tenant_session(tenant)
        session.add(build_order())
        session.commit()

    assert open_tenant_session("aurora").scalars(select(Order.order_id)).all() == ["ORD-2001"]
    assert open_tenant_session("bytekart").scalars(select(Order.order_id)).all() == ["ORD-2001"]
    assert open_tenant_session("greenleaf").scalars(select(Order.order_id)).all() == []


def test_migrated_tables_match_the_models(test_database_engine: Engine, tenant: str) -> None:
    """The migrations are written by hand, so nothing else notices when a model drifts."""

    with test_database_engine.connect() as connection:
        # The models name no schema, so the tenant's schema is made the default one.
        connection.execute(text(f"SET search_path TO {tenant}"))
        connection.commit()
        connection.dialect.default_schema_name = tenant

        migration_context = MigrationContext.configure(
            connection, opts={"compare_type": True, "compare_server_default": True}
        )

        assert compare_metadata(migration_context, all_tables_metadata) == []


def test_allowed_words_match_the_models(test_database_engine: Engine, tenant: str) -> None:
    """Alembic does not compare check constraints, so the word lists are compared here."""

    def quoted_words(sql: str) -> set[str]:
        return set(re.findall(r"'([^']+)'", sql))

    inspector = inspect(test_database_engine)

    for table in all_tables_metadata.sorted_tables:
        words_in_database = {
            constraint["name"]: quoted_words(constraint["sqltext"])
            for constraint in inspector.get_check_constraints(table.name, schema=tenant)
        }
        words_in_model = {
            str(constraint.name): quoted_words(str(constraint.sqltext))
            for constraint in table.constraints
            if isinstance(constraint, CheckConstraint)
        }

        assert words_in_database == words_in_model


def test_tenants_are_the_schemas_of_the_database(test_database_engine: Engine) -> None:
    with test_database_engine.connect() as connection:
        tenant_names = read_tenant_names(connection)

    assert {"aurora", "bytekart", "greenleaf"} <= set(tenant_names)

    # PostgreSQL's own schemas must never be taken for a brand.
    assert "public" not in tenant_names
    assert "information_schema" not in tenant_names
    assert not [name for name in tenant_names if name.startswith("pg_")]


def test_tenant_added_later_gets_every_table(
    test_database_engine: Engine, add_tenant: AddTenant
) -> None:
    """The earlier tenants are already fully migrated when this one is created."""

    add_tenant("newbrand")

    with test_database_engine.connect() as connection:
        assert "newbrand" in read_tenant_names(connection)

    tables_of_new_tenant = set(inspect(test_database_engine).get_table_names(schema="newbrand"))

    assert tables_of_new_tenant == set(all_tables_metadata.tables) | {"alembic_version"}


@pytest.mark.parametrize(
    "bad_tenant_name",
    ["public", "information_schema", "pg_brand", "Aurora", "1brand", "a; DROP SCHEMA aurora", ""],
)
def test_bad_tenant_name_is_rejected(
    test_database_engine: Engine, add_tenant: AddTenant, bad_tenant_name: str
) -> None:
    with pytest.raises(ValueError, match="cannot be a tenant name"):
        add_tenant(bad_tenant_name)

    with test_database_engine.connect() as connection:
        assert bad_tenant_name not in read_tenant_names(connection)
        assert "aurora" in read_tenant_names(connection)
