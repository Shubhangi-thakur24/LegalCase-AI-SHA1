"""add avatar_url to users for profile picture upload

Revision ID: 8e3f4d2c1b6a5f7e8d9c0b1a2f3e4d5c
Revises: 4f2a8c1b3d9e5f6a7b8c9d0e1f2a3b4c
Create Date: 2026-10-26

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "8e3f4d2c1b6a5f7e8d9c0b1a2f3e4d5c"
down_revision: Union[str, Sequence[str], None] = "4f2a8c1b3d9e5f6a7b8c9d0e1f2a3b4c"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("avatar_url", sa.String(500), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("users", "avatar_url")
