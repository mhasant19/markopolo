"""Create the policies table and make it append-only."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # A statement trigger also fires when no row matches, so a wrong update never passes quietly.
    # TRUNCATE is not blocked, because the tests use it to empty the tables.
    # The function is created in the tenant's own schema, so each tenant is self-contained.
    op.execute(
        """
        CREATE FUNCTION reject_change_to_append_only_table() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            RAISE EXCEPTION 'table %.% is append-only', TG_TABLE_SCHEMA, TG_TABLE_NAME;
        END;
        $$
        """
    )

    op.create_table(
        "policies",
        sa.Column("version", sa.Integer(), nullable=False, autoincrement=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("body", sa.Text(), nullable=False),
        sa.Column("rules", postgresql.JSONB(), nullable=False),
        sa.Column("created_by", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.PrimaryKeyConstraint("version", name="pk_policies"),
    )

    op.execute(
        """
        CREATE TRIGGER policies_append_only
        BEFORE UPDATE OR DELETE ON policies
        FOR EACH STATEMENT EXECUTE FUNCTION reject_change_to_append_only_table()
        """
    )


def downgrade() -> None:
    op.drop_table("policies")

    op.execute("DROP FUNCTION reject_change_to_append_only_table()")
