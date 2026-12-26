"""017 – Centre approval of new members

Revision ID: 017
Revises: 016
Create Date: 2026-12-26

Adds two profile states and who decided, when and why. No row is changed, so
everyone who is visible today stays visible.
"""

import sqlalchemy as sa
from alembic import op

revision = "017"
down_revision = "016"
branch_labels = None
depends_on = None

_BEFORE = "'draft', 'active', 'suspended', 'matched'"


def upgrade() -> None:
    for state in ("pending", "declined"):
        op.execute(f"ALTER TYPE profilestatus ADD VALUE IF NOT EXISTS '{state}'")
    op.add_column("profiles", sa.Column("reviewed_by_id", sa.UUID(), nullable=True))
    op.add_column(
        "profiles",
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.add_column(
        "profiles", sa.Column("decline_reason", sa.String(500), nullable=True)
    )
    op.create_foreign_key(
        "profiles_reviewed_by_id_fkey",
        "profiles",
        "users",
        ["reviewed_by_id"],
        ["id"],
        ondelete="SET NULL",
    )


def downgrade() -> None:
    op.drop_constraint("profiles_reviewed_by_id_fkey", "profiles", type_="foreignkey")
    for name in ("decline_reason", "reviewed_at", "reviewed_by_id"):
        op.drop_column("profiles", name)
    # PostgreSQL cannot remove a value from a type, so the type is replaced.
    # People who were not approved stay hidden.
    op.execute("ALTER TYPE profilestatus RENAME TO profilestatus_017")
    op.execute(f"CREATE TYPE profilestatus AS ENUM ({_BEFORE})")
    op.execute(
        """
        ALTER TABLE profiles ALTER COLUMN status TYPE profilestatus USING (
            CASE WHEN status::text IN ('pending', 'declined') THEN 'suspended'
                 ELSE status::text END
        )::profilestatus
        """
    )
    op.execute("DROP TYPE profilestatus_017")
