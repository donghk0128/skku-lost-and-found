"""Durable cleanup of Supabase Storage objects."""

from alembic import op
import sqlalchemy as sa

revision = "0020_storage_cleanup_jobs"
down_revision = "0019_chat_push_notifications"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "storage_cleanup_jobs",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("namespace", sa.String(5), nullable=False),
        sa.Column("storage_key", sa.String(255), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("ready_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("namespace", "storage_key", name="uq_storage_cleanup_object"),
        sa.CheckConstraint("namespace IN ('posts', 'chat')", name="ck_storage_cleanup_namespace"),
    )
    op.create_index("ix_storage_cleanup_jobs_ready", "storage_cleanup_jobs", ["ready_at"])


def downgrade():
    op.drop_index("ix_storage_cleanup_jobs_ready", table_name="storage_cleanup_jobs")
    op.drop_table("storage_cleanup_jobs")
