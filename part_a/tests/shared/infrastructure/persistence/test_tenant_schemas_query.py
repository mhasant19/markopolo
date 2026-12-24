"""Checks which schemas count as tenants."""

from sqlalchemy import Engine

from src.shared.infrastructure.persistence.tenant_schemas_query import read_tenant_names


def test_tenants_are_the_schemas_of_the_database(test_database_engine: Engine) -> None:
    with test_database_engine.connect() as connection:
        tenant_names = read_tenant_names(connection)

    assert {"aurora", "bytekart", "greenleaf"} <= set(tenant_names)

    # PostgreSQL's own schemas must never be taken for a brand.
    assert "public" not in tenant_names
    assert "information_schema" not in tenant_names
    assert not [name for name in tenant_names if name.startswith("pg_")]
