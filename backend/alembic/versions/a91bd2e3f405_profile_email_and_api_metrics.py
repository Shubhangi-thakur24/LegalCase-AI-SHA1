"""Add pending profile email and API request telemetry."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "a91bd2e3f405"
down_revision = "f9a1b2c3d4e5"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("pending_email", sa.String(255), nullable=True))
    op.create_index("ix_users_pending_email", "users", ["pending_email"], unique=True)
    op.create_table(
        "api_request_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("route", sa.String(200), nullable=False),
        sa.Column("method", sa.String(10), nullable=False),
        sa.Column("status_code", sa.Integer(), nullable=False),
        sa.Column("duration_ms", sa.Float(), nullable=False),
        sa.Column("request_id", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_api_metrics_created", "api_request_metrics", ["created_at"])
    op.create_index("ix_api_metrics_route_created", "api_request_metrics", ["route", "created_at"])


def downgrade() -> None:
    op.drop_index("ix_api_metrics_route_created", table_name="api_request_metrics")
    op.drop_index("ix_api_metrics_created", table_name="api_request_metrics")
    op.drop_table("api_request_metrics")
    op.drop_index("ix_users_pending_email", table_name="users")
    op.drop_column("users", "pending_email")
