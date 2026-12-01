"""add last_synced_at to personal library tables

Revision ID: 001_last_synced_at
Revises: a1b2c3d4e5f6
Create Date: 2026-11-22 15:30:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision: str = "001_last_synced_at"
down_revision: Union[str, Sequence[str], None] = "a1b2c3d4e5f6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add last_synced_at to all 6 personal library tables
    tables = [
        "library_bookmarks",
        "library_highlights",
        "library_notes",
        "library_collections",
        "library_reading_progress",
        "library_reading_history",
    ]
    
    for table in tables:
        op.add_column(
            table,
            sa.Column(
                "last_synced_at",
                sa.DateTime(timezone=True),
                nullable=True,
            ),
        )
        # Add index for efficient sync queries
        op.create_index(
            f"ix_{table}_last_synced",
            table,
            ["last_synced_at"],
        )


def downgrade() -> None:
    tables = [
        "library_bookmarks",
        "library_highlights",
        "library_notes",
        "library_collections",
        "library_reading_progress",
        "library_reading_history",
    ]
    
    for table in tables:
        op.drop_index(f"ix_{table}_last_synced", table_name=table)
        op.drop_column(table, "last_synced_at")
