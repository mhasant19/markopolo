"""${message}"""

import sqlalchemy as sa
from alembic import op

from src.shared.domain.tenants import TENANT_NAMES

revision = ${repr(up_revision)}
down_revision = ${repr(down_revision)}
branch_labels = ${repr(branch_labels)}
depends_on = ${repr(depends_on)}


def upgrade() -> None:
    for schema in TENANT_NAMES:
        ${upgrades if upgrades else "pass"}


def downgrade() -> None:
    for schema in TENANT_NAMES:
        ${downgrades if downgrades else "pass"}
