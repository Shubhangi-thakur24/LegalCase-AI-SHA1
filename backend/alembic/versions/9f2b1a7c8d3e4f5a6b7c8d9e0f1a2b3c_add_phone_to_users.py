"""add phone to users for phone-based OTP sign in / sign up

Revision ID: 9f2b1a7c8d3e4f5a6b7c8d9e0f1a2b3c
Revises: 8e3f4d2c1b6a5f7e8d9c0b1a2f3e4d5c
Create Date: 2026-10-26

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "9f2b1a7c8d3e4f5a6b7c8d9e0f1a2b3c"
down_revision: Union[str, Sequence[str], None] = "8e3f4d2c1b6a5f7e8d9c0b1a2f3e4d5c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("phone", sa.String(20), nullable=True, unique=True, index=True),
    )


def downgrade() -> None:
    op.drop_column("users", "phone")
