"""Reads which tenants exist.

A tenant is a schema in the database, and the database is the only place that lists them.
A brand is added by creating its schema and migrating it, with no change to the code.
"""

from sqlalchemy import Connection, text

# Schemas that exist in every PostgreSQL database and never hold a tenant's tables.
NON_TENANT_SCHEMA_NAMES = ("public", "information_schema")

# ponytail: every schema that is not PostgreSQL's own counts as a tenant. A schema made for
# another purpose, such as by an extension, would be taken for a brand. If one is ever
# needed, keep a tenants table and read that instead.
_TENANT_SCHEMA_NAMES_SQL = text(
    """
    SELECT nspname
    FROM pg_namespace
    WHERE NOT starts_with(nspname, 'pg_')
      AND nspname <> ALL(:non_tenant_schema_names)
    ORDER BY nspname
    """
)


def read_tenant_names(connection: Connection) -> list[str]:
    """Return the name of every tenant schema, in alphabetical order.

    The connection is a synchronous one, because Alembic has no other kind. The app calls this
    through `run_sync`.
    """

    rows = connection.scalars(
        _TENANT_SCHEMA_NAMES_SQL, {"non_tenant_schema_names": list(NON_TENANT_SCHEMA_NAMES)}
    )

    return list(rows)
