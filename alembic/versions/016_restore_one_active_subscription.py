"""016 – Restore the rule of one active membership per member and centre

Revision ID: 016
Revises: 015
Create Date: 2026-12-24

Migration 009 added this unique index. Migration f52613eb5836 dropped it by
accident, because the model did not declare it.
"""

import sqlalchemy as sa
from alembic import op

revision = "016"
down_revision = "015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    duplicates = op.get_bind().scalar(
        sa.text(
            """
            SELECT count(*) FROM (
                SELECT 1 FROM member_subscriptions
                WHERE status = 'active'
                GROUP BY user_id, tenant_id
                HAVING count(*) > 1
            ) AS d
            """
        )
    )
    if duplicates:
        # Which plan to keep is the centre's decision, so nothing is changed here.
        raise RuntimeError(
            f"{duplicates} member(s) have more than one active membership. "
            "Cancel the extra ones in member_subscriptions, then run this again."
        )
    op.create_index(
        "uq_one_active_sub_per_member",
        "member_subscriptions",
        ["user_id", "tenant_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )


def downgrade() -> None:
    op.drop_index("uq_one_active_sub_per_member", table_name="member_subscriptions")
