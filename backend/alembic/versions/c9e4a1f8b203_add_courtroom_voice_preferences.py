"""Add courtroom_voice_preferences to users and voice_preferences + session_config to courtroom_sessions."""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "c9e4a1f8b203"
down_revision: Union[str, Sequence[str], None] = "f5a6b7c8d9e0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "users",
        sa.Column("courtroom_voice_preferences", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "courtroom_sessions",
        sa.Column("voice_preferences", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )
    op.add_column(
        "courtroom_sessions",
        sa.Column("session_config", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("courtroom_sessions", "session_config")
    op.drop_column("courtroom_sessions", "voice_preferences")
    op.drop_column("users", "courtroom_voice_preferences")
