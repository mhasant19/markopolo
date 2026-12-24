"""Loads every module's ORM models.

A foreign key between modules, such as refunds to orders, is resolved by table name. That
works only when both models have been imported, so anything that opens the database takes
the models' metadata from here.
"""

from src.modules.audit.infrastructure import audit_models  # noqa: F401
from src.modules.conversations.infrastructure import conversations_models  # noqa: F401
from src.modules.orders.infrastructure import orders_models  # noqa: F401
from src.modules.policies.infrastructure import policies_models  # noqa: F401
from src.modules.refunds.infrastructure import refunds_models  # noqa: F401
from src.shared.infrastructure.persistence.base_models import BaseModel

all_tables_metadata = BaseModel.metadata
