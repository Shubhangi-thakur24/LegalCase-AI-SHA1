"""add firebase_uid to users for firebase auth identity mapping

Revision ID: 4f2a8c1b3d9e5f6a7b8c9d0e1f2a3b4c
Revises: 19a4d2f67c10
Create Date: 2026-10-25

"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "4f2a8c1b3d9e5f6a7b8c9d0e1f2a3b4c"
down_revision: Union[str, Sequence[str], None] = "19a4d2f67c10"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("firebase_uid", sa.String(128), nullable=True, unique=True, index=True),
    )


def downgrade() -> None:
    op.drop_column("users", "firebase_uid")

