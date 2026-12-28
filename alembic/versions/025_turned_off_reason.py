"""025 – Why Varanbook turned a centre off, for its staff to read

Revision ID: 025
Revises: 024
Create Date: 2026-12-28
"""

import sqlalchemy as sa

from alembic import op

revision = "025"
down_revision = "024"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "tenants", sa.Column("turned_off_reason", sa.String(300), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("tenants", "turned_off_reason")
