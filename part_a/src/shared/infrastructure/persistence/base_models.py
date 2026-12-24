"""What every ORM model shares: the declarative base and the fixed-word check constraint."""

from enum import StrEnum

from sqlalchemy import CheckConstraint, MetaData
from sqlalchemy.orm import DeclarativeBase

# Predictable names let a later migration refer to a constraint without looking it up.
CONSTRAINT_NAMES = {
    "pk": "pk_%(table_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "ix": "ix_%(table_name)s_%(column_0_N_name)s",
}


class BaseModel(DeclarativeBase):
    """Base of every ORM model.

    No model names a schema. Every tenant has the same tables, and the tenant's schema is
    chosen when a session is opened.
    """

    metadata = MetaData(naming_convention=CONSTRAINT_NAMES)


def allowed_words_check(column_name: str, words: type[StrEnum]) -> CheckConstraint:
    """Limit a text column to a fixed set of words.

    This is used in place of a PostgreSQL enum type, because changing the words is then an
    ordinary constraint change.
    """

    quoted_words = ", ".join(f"'{word}'" for word in words)

    return CheckConstraint(f"{column_name} IN ({quoted_words})", name=column_name)
