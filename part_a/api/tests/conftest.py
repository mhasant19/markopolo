"""Fixtures shared by every test: an empty migrated database, the web app, and its log."""

import io
import json
import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Iterator

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.schema import DropSchema

from cli import create_tenants
from src.bootstrap.application import create_application
from src.bootstrap.orm_models import all_tables_metadata
from src.config.settings import Settings
from src.shared.infrastructure.logging.application_logger import create_log_formatter
from src.shared.infrastructure.persistence import database
from src.shared.infrastructure.persistence.tenant_schemas_query import read_tenant_names
from tests.fixtures.database_url import read_test_database_url
from tests.fixtures.fake_payment_provider import PAID, FakePaymentProvider

# The tenants the tests create for themselves. The app has no such list: it reads the
# tenants from the schemas of the database it is pointed at.
TEST_TENANT_NAMES = ("aurora", "bytekart", "greenleaf")

OpenTenantSession = Callable[[str], Awaitable[AsyncSession]]
AddTenant = Callable[[str], None]

# Throwaway values. They only have to differ from each other.
TEST_WEBHOOK_KEY = "test-webhook-key"
TEST_ADMIN_PASSWORD = "test-admin-password"
TEST_AURORA_ADMIN_PASSWORD = "test-aurora-admin-password"

# The name and password of a person who may use the admin endpoints.
SIGNED_IN = ("Rahim", TEST_ADMIN_PASSWORD)


@pytest.fixture(scope="session")
def anyio_backend() -> str:
    """Run async tests on asyncio, as the web server does."""

    return "asyncio"


@pytest.fixture(scope="session")
def test_database_engine() -> Iterator[Engine]:
    """Connect to the test database and rebuild its tenants from nothing.

    This engine is synchronous, like the migrations it serves. The app has its own.

    Every tenant schema is dropped first, so each run proves that the migrations build a
    tenant from scratch.
    """

    test_database_url = read_test_database_url()

    engine = create_engine(test_database_url)

    with engine.begin() as connection:
        for tenant_name in read_tenant_names(connection):
            connection.execute(DropSchema(tenant_name, cascade=True))

    create_tenants(list(TEST_TENANT_NAMES), test_database_url)

    yield engine
    engine.dispose()


@pytest.fixture(params=TEST_TENANT_NAMES)
def tenant(request: pytest.FixtureRequest) -> str:
    """Run the test once for each test tenant."""

    return request.param


@pytest.fixture
def add_tenant(test_database_engine: Engine) -> AddTenant:
    """Give the test a function that adds a tenant the way the `create-tenant` command does."""

    def add(tenant_name: str) -> None:
        create_tenants([tenant_name], test_database_engine.url)

    return add


@pytest.fixture(autouse=True)
def empty_test_database(test_database_engine: Engine) -> None:
    """Empty every table of every tenant before each test."""

    with test_database_engine.begin() as connection:
        table_names = ", ".join(
            f"{tenant_name}.{table_name}"
            for tenant_name in read_tenant_names(connection)
            for table_name in all_tables_metadata.tables
        )

        connection.execute(text(f"TRUNCATE {table_names}"))


@pytest.fixture
async def open_tenant_session(test_database_engine: Engine) -> AsyncIterator[OpenTenantSession]:
    """Give the test a function that opens a session on one tenant's schema."""

    engine = database.create_database_engine(
        test_database_engine.url.render_as_string(hide_password=False)
    )
    opened_sessions: list[AsyncSession] = []

    async def open_session(tenant: str) -> AsyncSession:
        session = await database.open_tenant_session(engine, tenant)
        opened_sessions.append(session)
        return session

    yield open_session

    for session in opened_sessions:
        await session.close()

    await engine.dispose()


@pytest.fixture
def settings(test_database_engine: Engine) -> Settings:
    """Settings that point at the test database, with nothing taken from the environment."""

    return Settings(
        _env_file=None,
        database_url=test_database_engine.url.render_as_string(hide_password=False),
        payments_base_url="http://localhost:9000",
        llm_primary_base_url="http://primary.test/v1",
        llm_primary_model="test/primary",
        llm_policy_judge_1_base_url="http://judge-1.test/v1",
        llm_policy_judge_1_model="test/judge-1",
        llm_policy_judge_2_base_url="http://judge-2.test/v1",
        llm_policy_judge_2_model="test/judge-2",
        llm_fallback_base_url="http://fallback.test/v1",
        llm_fallback_model="test/fallback",
        webhook_secret_key=TEST_WEBHOOK_KEY,
        admin_password=TEST_ADMIN_PASSWORD,
        brand_admin_passwords={"aurora": TEST_AURORA_ADMIN_PASSWORD},
        llm_primary_api_key="test-primary-llm-key",
        llm_policy_judge_1_api_key="test-judge-1-llm-key",
        llm_policy_judge_2_api_key="test-judge-2-llm-key",
        llm_fallback_api_key="test-fallback-llm-key",
    )


@pytest.fixture
def application(settings: Settings) -> FastAPI:
    """Build the web app on the test database, with a payment provider that moves no money."""

    application = create_application(settings)
    application.state.payment_provider = FakePaymentProvider(PAID)

    return application


@pytest.fixture
def client(application: FastAPI) -> Iterator[TestClient]:
    """Call the running web app. An unexpected error in the app is raised in the test."""

    with TestClient(application) as client:
        yield client


@pytest.fixture
def log_output() -> Iterator[io.StringIO]:
    """Collect every log line, in the format used in production."""

    output = io.StringIO()
    handler = logging.StreamHandler(output)
    handler.setFormatter(create_log_formatter([TEST_WEBHOOK_KEY, TEST_ADMIN_PASSWORD]))

    root_logger = logging.getLogger()
    earlier_level = root_logger.level
    root_logger.addHandler(handler)
    root_logger.setLevel(logging.INFO)
    yield output
    root_logger.removeHandler(handler)
    root_logger.setLevel(earlier_level)


def read_application_log_entries(log_output: io.StringIO) -> list[dict]:
    """Return the app's own log lines. The test client logs its requests there too."""

    log_entries = map(json.loads, log_output.getvalue().splitlines())

    return [log_entry for log_entry in log_entries if log_entry["logger"] == "markopolo_fde"]


def read_warnings(log_output: io.StringIO) -> list[dict]:
    return [
        log_entry
        for log_entry in read_application_log_entries(log_output)
        if log_entry["level"] == "warning"
    ]
