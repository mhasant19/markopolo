"""Runs the migrations once for every tenant schema of one database.

A tenant is a schema, and the database is the only place that lists the tenants. The
migrations name no schema: each run points the connection at one tenant's schema, and that
schema keeps its own version table. So a tenant added later still starts at the first
migration and ends with every table.

    alembic upgrade head                      migrates every tenant that exists
    alembic -x tenant=aurora upgrade head     creates the tenant `aurora` first, then the same

The second form is what `uv run cli.py create-tenant aurora` runs.

Migrations are written by hand. Autogenerate is left switched off by giving Alembic no
metadata.
"""

import logging
import re
from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection, create_engine, pool, text
from sqlalchemy.schema import CreateSchema

from src.config.settings import DatabaseSettings
from src.shared.infrastructure.persistence.tenant_schemas_query import (
    NON_TENANT_SCHEMA_NAMES,
    read_tenant_names,
)

logger = logging.getLogger("alembic.env")

# A tenant name is used as a schema name and arrives in every webhook request, so it is
# kept to lower-case letters, digits and underscores. 63 characters is PostgreSQL's limit.
TENANT_NAME_PATTERN = re.compile(r"[a-z][a-z0-9_]{0,62}")


def run_migrations() -> None:
    """Create the tenants asked for, then migrate every tenant schema in turn."""

    # Tests pass the test database here. Everything else uses the app settings.
    database_url = context.config.attributes.get("database_url") or DatabaseSettings().database_url

    engine = create_engine(database_url, poolclass=pool.NullPool)

    with engine.connect() as connection:
        for new_tenant_name in _read_new_tenant_names():
            _create_tenant_schema(connection, new_tenant_name)

        tenant_names = read_tenant_names(connection)
        connection.commit()

        if not tenant_names:
            logger.warning(
                "No tenant schema exists, so nothing was migrated. "
                "Create one with: uv run cli.py create-tenant <name>"
            )

        for tenant_name in tenant_names:
            _migrate_tenant_schema(connection, tenant_name)


def _read_new_tenant_names() -> list[str]:
    """Return the names given on the command line as `-x tenant=<name>`, one per `-x`."""

    return [
        argument.removeprefix("tenant=")
        for argument in context.get_x_argument()
        if argument.startswith("tenant=")
    ]


def _create_tenant_schema(connection: Connection, tenant_name: str) -> None:
    """Create the schema of a new tenant. An existing one is left as it is."""

    is_reserved = tenant_name in NON_TENANT_SCHEMA_NAMES or tenant_name.startswith("pg_")

    if is_reserved or not TENANT_NAME_PATTERN.fullmatch(tenant_name):
        raise ValueError(
            f"{tenant_name!r} cannot be a tenant name. Use lower-case letters, digits and "
            "underscores, starting with a letter, and not a name PostgreSQL uses itself."
        )

    logger.info("Creating the schema of tenant %s if it does not exist", tenant_name)
    connection.execute(CreateSchema(tenant_name, if_not_exists=True))


def _migrate_tenant_schema(connection: Connection, tenant_name: str) -> None:
    """Run the migrations with one tenant's schema as the only schema on the search path."""

    quoted_tenant_name = connection.dialect.identifier_preparer.quote(tenant_name)
    connection.execute(text(f"SET search_path TO {quoted_tenant_name}"))
    connection.commit()

    # Alembic looks for its version table in the schema the dialect believes is the default.
    connection.dialect.default_schema_name = tenant_name

    logger.info("Migrating tenant %s", tenant_name)
    context.configure(connection=connection)

    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise RuntimeError("Offline mode is not supported. Run the migrations against a database.")

if context.config.config_file_name is not None:
    fileConfig(context.config.config_file_name, disable_existing_loggers=False)

run_migrations()
