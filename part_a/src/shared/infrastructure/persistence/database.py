"""Opens the database: one engine for the whole app, and one session per tenant request."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, create_async_engine

from src.config.constants import DATABASE_POOL_MAX_OVERFLOW, DATABASE_POOL_SIZE
from src.shared.domain.errors import UnknownTenantError
from src.shared.infrastructure.persistence.tenant_schemas_query import read_tenant_names


def create_database_engine(database_url: str) -> AsyncEngine:
    """Create the engine. Call this once, because each engine has its own connection pool."""

    return create_async_engine(
        database_url,
        pool_size=DATABASE_POOL_SIZE,
        max_overflow=DATABASE_POOL_MAX_OVERFLOW,
        # Replaces connections that died while idle, for example when PostgreSQL restarted.
        pool_pre_ping=True,
    )


async def list_tenants(engine: AsyncEngine) -> list[str]:
    """Return the name of every tenant, in alphabetical order."""

    async with engine.connect() as connection:
        return await connection.run_sync(read_tenant_names)


async def open_tenant_session(engine: AsyncEngine, tenant_name: str) -> AsyncSession:
    """Open a session in which every query goes to one tenant's schema.

    The name comes from a request. It is only compared with the tenants that exist, and
    never reaches SQL unless it is one of them. The caller closes the session.
    """

    # This connection is returned before the session takes its own, so a request never
    # holds one connection while it waits for a second.
    if tenant_name not in await list_tenants(engine):
        raise UnknownTenantError("There is no such tenant")

    tenant_engine = engine.execution_options(schema_translate_map={None: tenant_name})

    # A row stays readable after a commit. By default its next use would query the database
    # again, and an async session cannot do that from a plain attribute.
    return AsyncSession(tenant_engine, expire_on_commit=False)


async def check_database_answers(engine: AsyncEngine) -> None:
    """Run a trivial query. It raises an error when the database cannot be reached."""

    async with engine.connect() as connection:
        await connection.execute(text("SELECT 1"))
