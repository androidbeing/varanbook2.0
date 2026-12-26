"""018 – The kinds of alert that a person switched off

Revision ID: 018
Revises: 017
Create Date: 2026-12-26
"""

import sqlalchemy as sa
from alembic import op

revision = "018"
down_revision = "017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "users", sa.Column("muted_alerts", sa.ARRAY(sa.String()), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("users", "muted_alerts")
