"""Checks that the hand-written migrations build the tables the ORM models describe."""

import re

from alembic.autogenerate import compare_metadata
from alembic.migration import MigrationContext
from sqlalchemy import CheckConstraint, Engine, inspect, text

from src.bootstrap.orm_models import all_tables_metadata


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
