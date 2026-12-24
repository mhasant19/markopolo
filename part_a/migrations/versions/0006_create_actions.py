"""Create the actions table."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "actions",
        sa.Column("id", sa.Uuid(), nullable=False, server_default=sa.func.gen_random_uuid()),
        sa.Column("event_id", sa.Text(), nullable=False),
        sa.Column("order_id", sa.Text(), nullable=True),
        sa.Column("type", sa.Text(), nullable=False),
        sa.Column(
            "arguments",
            postgresql.JSONB(),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("id", name="pk_actions"),
        sa.ForeignKeyConstraint(
            ["event_id"], ["events.event_id"], name="fk_actions_event_id_events"
        ),
        sa.UniqueConstraint("event_id", name="uq_actions_event_id"),
        sa.CheckConstraint(
            "type IN ('order_lookup', 'cancellation', 'address_change', "
            "'refund_request', 'handover')",
            name="ck_actions_type",
        ),
        sa.CheckConstraint(
            "outcome IN ('executed', 'refused', 'needs_human', 'not_found', 'already_done', "
            "'pending_approval', 'auto_approved', 'already_requested', "
            "'skipped_late', 'opened')",
            name="ck_actions_outcome",
        ),
    )


def downgrade() -> None:
    op.drop_table("actions")
