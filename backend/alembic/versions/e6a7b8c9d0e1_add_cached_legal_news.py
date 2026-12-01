"""Add deduplicated legal news cache and refresh status."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "e6a7b8c9d0e1"
down_revision = "d4e5f6a7b8c9"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "legal_news_articles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("headline", sa.String(500), nullable=False),
        sa.Column("original_url", sa.String(1500), nullable=False, unique=True),
        sa.Column("publisher", sa.String(255), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True)),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("category", sa.String(100), nullable=False),
        sa.Column("original_description", sa.String(1200)),
        sa.Column("ai_summary", sa.String(1200)),
        sa.Column("why_it_matters", sa.String(600)),
        sa.Column("source_type", sa.String(40), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_legal_news_published", "legal_news_articles", ["published_at"])
    op.create_index("ix_legal_news_category", "legal_news_articles", ["category"])
    op.create_table(
        "legal_news_refresh",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("last_started_at", sa.DateTime(timezone=True)),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("last_error_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.String(300)),
        sa.Column("articles_retrieved", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("articles_added", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade() -> None:
    op.drop_table("legal_news_refresh")
    op.drop_index("ix_legal_news_category", table_name="legal_news_articles")
    op.drop_index("ix_legal_news_published", table_name="legal_news_articles")
    op.drop_table("legal_news_articles")
