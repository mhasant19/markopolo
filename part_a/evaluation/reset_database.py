"""Brings the test database to a known state: all fixtures, and nothing else."""

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from cli import create_tenants
from src.bootstrap.orm_models import all_tables_metadata
from tests.fixtures.database_url import read_test_database_url
from tests.fixtures.order_fixtures import ORDERS
from tests.fixtures.policy_fixtures import POLICY_VERSIONS
from tests.fixtures.row_builders import build_order, build_policy

TENANTS = ("aurora", "bytekart", "greenleaf")


def connect_to_test_database() -> Engine:
    """Connect, and refuse any database that is not the test database.

    The name is asked of the server itself, so a wrong address cannot get past this.
    """

    engine = create_engine(read_test_database_url())

    with engine.connect() as connection:
        database_name = connection.scalar(text("SELECT current_database()"))

    if not database_name.endswith("_test"):
        raise RuntimeError(f"{database_name} is not the test database, so it is not emptied")

    return engine


def reset_test_database(engine: Engine) -> None:
    """Empty every table and insert every policy and order fixture."""

    create_tenants(list(TENANTS), engine.url)

    for tenant in TENANTS:
        with open_session(engine, tenant) as session:
            tables = ", ".join(f"{tenant}.{name}" for name in all_tables_metadata.tables)
            session.execute(text(f"TRUNCATE {tables}"))
            session.add_all(
                build_policy(**values)
                for (policy_tenant, _), values in POLICY_VERSIONS.items()
                if policy_tenant == tenant
            )
            session.add_all(
                build_order(**order.values) for order in ORDERS.values() if order.tenant == tenant
            )
            session.commit()


def open_session(engine: Engine, tenant: str) -> Session:
    return Session(engine.execution_options(schema_translate_map={None: tenant}))
