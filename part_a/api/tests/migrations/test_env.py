"""Checks how the migration runner creates and migrates tenants."""

import pytest
from sqlalchemy import Engine, inspect

from src.bootstrap.orm_models import all_tables_metadata
from src.shared.infrastructure.persistence.tenant_schemas_query import read_tenant_names
from tests.conftest import AddTenant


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
