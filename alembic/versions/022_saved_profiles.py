"""022 – Profiles that members save

Revision ID: 022
Revises: 021
Create Date: 2026-12-28
"""

import sqlalchemy as sa

from alembic import op

revision = "022"
down_revision = "021"
branch_labels = None
depends_on = None


def _owner(name: str, table: str) -> sa.Column:
    return sa.Column(
        name,
        sa.UUID(),
        sa.ForeignKey(f"{table}.id", ondelete="CASCADE"),
        nullable=False,
    )


def upgrade() -> None:
    op.create_table(
        "saved_profiles",
        sa.Column("id", sa.UUID(), primary_key=True),
        _owner("tenant_id", "tenants"),
        _owner("profile_id", "profiles"),
        _owner("saved_profile_id", "profiles"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("profile_id", "saved_profile_id", name="uq_saved_pair"),
    )
    op.create_index(
        "ix_saved_profiles_saved_profile_id", "saved_profiles", ["saved_profile_id"]
    )


def downgrade() -> None:
    op.drop_table("saved_profiles")
