"""Add phone verification persistence and user contact columns.

Revision ID: c3d4e5f6a7b8
Revises: 9f2b1a7c8d3e4f5a6b7c8d9e0f1a2b3c
Create Date: 2026-10-26

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3d4e5f6a7b8"
down_revision: Union[str, Sequence[str], None] = "9f2b1a7c8d3e4f5a6b7c8d9e0f1a2b3c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "phone_verifications",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("proof_hash", sa.String(128), nullable=False),
        sa.Column("firebase_uid", sa.String(128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("proof_hash"),
    )
    op.create_index("ix_phone_verifications_phone", "phone_verifications", ["phone"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_phone_verifications_phone", table_name="phone_verifications")
    op.drop_table("phone_verifications")
