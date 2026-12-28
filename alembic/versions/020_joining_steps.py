"""020 – Joining in steps, and photos that only the centre sees

Revision ID: 020
Revises: 019
Create Date: 2026-12-28
"""

import sqlalchemy as sa
from alembic import op

revision = "020"
down_revision = "019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("profiles", sa.Column("filled_for", sa.String(20), nullable=True))
    op.add_column("profiles", sa.Column("join_step", sa.Integer(), nullable=True))
    op.add_column(
        "profiles",
        sa.Column(
            "photos_centre_only",
            sa.Boolean(),
            server_default=sa.false(),
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("profiles", "photos_centre_only")
    op.drop_column("profiles", "join_step")
    op.drop_column("profiles", "filled_for")
