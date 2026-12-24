"""Opens the database: one engine for the whole app, and one session per tenant request."""

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.orm import Session

from src.config.constants import DATABASE_POOL_MAX_OVERFLOW, DATABASE_POOL_SIZE
from src.shared.domain.errors import UnknownTenantError
from src.shared.infrastructure.persistence.tenant_schemas_query import read_tenant_names


def create_database_engine(database_url: str) -> Engine:
    """Create the engine. Call this once, because each engine has its own connection pool."""

    return create_engine(
        database_url,
        pool_size=DATABASE_POOL_SIZE,
        max_overflow=DATABASE_POOL_MAX_OVERFLOW,
        # Replaces connections that died while idle, for example when PostgreSQL restarted.
        pool_pre_ping=True,
    )


def open_tenant_session(engine: Engine, tenant_name: str) -> Session:
    """Open a session in which every query goes to one tenant's schema.

    The name comes from a request. It is only compared with the tenants that exist, and
    never reaches SQL unless it is one of them. The caller closes the session.
    """

    # This connection is returned before the session takes its own, so a request never
    # holds one connection while it waits for a second.
    with engine.connect() as connection:
        tenant_names = read_tenant_names(connection)

    if tenant_name not in tenant_names:
        raise UnknownTenantError("There is no such tenant")

    tenant_engine = engine.execution_options(schema_translate_map={None: tenant_name})

    return Session(tenant_engine)


def check_database_answers(engine: Engine) -> None:
    """Run a trivial query. It raises an error when the database cannot be reached."""

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
