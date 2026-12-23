"""015 – Member devices, blocks, reports and account deletion

Revision ID: 015
Revises:     014
Create Date: 2026-12-23
"""

import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision = "015"
down_revision = "014"
branch_labels = None
depends_on = None


def _id() -> sa.Column:
    return sa.Column("id", UUID(as_uuid=True), primary_key=True)


def _ref(name: str, target: str, ondelete: str, nullable: bool = False) -> sa.Column:
    return sa.Column(
        name,
        UUID(as_uuid=True),
        sa.ForeignKey(target, ondelete=ondelete),
        nullable=nullable,
    )


def _created_at() -> sa.Column:
    return sa.Column(
        "created_at",
        sa.DateTime(timezone=True),
        server_default=sa.func.now(),
        nullable=False,
    )


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("deletion_requested_at", sa.DateTime(timezone=True))
    )
    op.add_column(
        "users",
        sa.Column(
            "erased_at",
            sa.DateTime(timezone=True),
            comment="Personal details removed; row kept only for payment records",
        ),
    )

    op.create_table(
        "user_devices",
        _id(),
        _ref("user_id", "users.id", "CASCADE"),
        sa.Column("token", sa.String(512), nullable=False, unique=True),
        sa.Column("platform", sa.String(10), nullable=False),
        sa.Column("app_version", sa.String(30)),
        sa.Column("locale", sa.String(10)),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        _created_at(),
    )
    op.create_index("ix_user_devices_user_id", "user_devices", ["user_id"])

    op.create_table(
        "member_blocks",
        _id(),
        _ref("tenant_id", "tenants.id", "CASCADE"),
        _ref("blocker_user_id", "users.id", "CASCADE"),
        _ref("blocked_user_id", "users.id", "CASCADE"),
        sa.Column("pair_key", sa.String(73), nullable=False, unique=True),
        _created_at(),
    )
    op.create_index(
        "ix_member_blocks_blocker_user_id", "member_blocks", ["blocker_user_id"]
    )
    op.create_index(
        "ix_member_blocks_blocked_user_id", "member_blocks", ["blocked_user_id"]
    )

    op.create_table(
        "member_reports",
        _id(),
        _ref("tenant_id", "tenants.id", "CASCADE"),
        _ref("reporter_user_id", "users.id", "SET NULL", nullable=True),
        _ref("reported_user_id", "users.id", "SET NULL", nullable=True),
        sa.Column("reason", sa.String(30), nullable=False),
        sa.Column("details", sa.Text),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("resolution_note", sa.Text),
        _ref("resolved_by_id", "users.id", "SET NULL", nullable=True),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        _created_at(),
    )
    for column in ("tenant_id", "reported_user_id", "status"):
        op.create_index(f"ix_member_reports_{column}", "member_reports", [column])


def downgrade() -> None:
    op.drop_table("member_reports")
    op.drop_table("member_blocks")
    op.drop_table("user_devices")
    op.drop_column("users", "erased_at")
    op.drop_column("users", "deletion_requested_at")
