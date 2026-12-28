"""023 – Payments that members report

Revision ID: 023
Revises: 022
Create Date: 2026-12-28
"""

import sqlalchemy as sa

from alembic import op

revision = "023"
down_revision = "022"
branch_labels = None
depends_on = None


def _link(name: str, table: str, ondelete: str, nullable: bool = False) -> sa.Column:
    return sa.Column(
        name,
        sa.UUID(),
        sa.ForeignKey(f"{table}.id", ondelete=ondelete),
        nullable=nullable,
    )


def upgrade() -> None:
    op.create_table(
        "payment_claims",
        sa.Column("id", sa.UUID(), primary_key=True),
        _link("tenant_id", "tenants", "CASCADE"),
        _link("user_id", "users", "CASCADE"),
        _link("plan_template_id", "membership_plan_templates", "RESTRICT"),
        sa.Column("price_inr", sa.Numeric(10, 2), nullable=False),
        sa.Column("reference", sa.String(35)),
        sa.Column("proof_key", sa.String(255)),
        sa.Column("status", sa.String(10), nullable=False),
        sa.Column("note", sa.Text()),
        _link("decided_by_id", "users", "SET NULL", nullable=True),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index("ix_payment_claims_user_id", "payment_claims", ["user_id"])
    op.create_index(
        "ix_payment_claims_centre", "payment_claims", ["tenant_id", "status"]
    )
    op.create_index(
        "uq_one_waiting_claim_per_member",
        "payment_claims",
        ["user_id"],
        unique=True,
        postgresql_where=sa.text("status = 'waiting'"),
    )


def downgrade() -> None:
    op.drop_table("payment_claims")
