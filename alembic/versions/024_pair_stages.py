"""024 – How far two families are, as the centre's staff say

Revision ID: 024
Revises: 023
Create Date: 2026-12-28
"""

import sqlalchemy as sa

from alembic import op

revision = "024"
down_revision = "023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("shortlists", sa.Column("stage", sa.String(10), nullable=True))
    op.add_column("shortlists", sa.Column("stage_note", sa.String(200), nullable=True))


def downgrade() -> None:
    op.drop_column("shortlists", "stage_note")
    op.drop_column("shortlists", "stage")
