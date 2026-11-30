"""add platform_goal to users

Revision ID: b8c9d0e1f2a3
Revises: a7b8c9d0e1f2
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "b8c9d0e1f2a3"
down_revision: Union[str, Sequence[str], None] = "a7b8c9d0e1f2"
branch_labels = None
depends_on = None


def _column_exists(column_name: str) -> bool:
    bind = op.get_bind()
    result = bind.execute(
        sa.text(
            "SELECT 1 FROM information_schema.columns "
            "WHERE table_name = 'users' AND column_name = :name"
        ),
        {"name": column_name},
    )
    return result.scalar() is not None


def upgrade() -> None:
    if not _column_exists("platform_goal"):
        op.add_column("users", sa.Column("platform_goal", sa.String(50), nullable=True))


def downgrade() -> None:
    if _column_exists("platform_goal"):
        op.drop_column("users", "platform_goal")