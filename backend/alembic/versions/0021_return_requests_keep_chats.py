"""Allow return requests without a second post; completing posts keeps chats open."""

from alembic import op
import sqlalchemy as sa

revision = "0021_return_requests_keep_chats"
down_revision = "0020_storage_cleanup_jobs"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("return_pairs") as batch:
        batch.alter_column("lost_post_id", existing_type=sa.Uuid(), nullable=True)
        batch.alter_column("found_post_id", existing_type=sa.Uuid(), nullable=True)
        batch.drop_constraint("ck_return_pairs_distinct_posts", type_="check")
        batch.create_check_constraint(
            "ck_return_pairs_distinct_posts",
            "(lost_post_id IS NOT NULL OR found_post_id IS NOT NULL) AND "
            "(lost_post_id IS NULL OR found_post_id IS NULL OR lost_post_id <> found_post_id)",
        )


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text(
        "SELECT 1 FROM return_pairs WHERE lost_post_id IS NULL OR found_post_id IS NULL LIMIT 1"
    )).first():
        raise RuntimeError("Return requests without a second post must be resolved before downgrade")
    with op.batch_alter_table("return_pairs") as batch:
        batch.drop_constraint("ck_return_pairs_distinct_posts", type_="check")
        batch.create_check_constraint("ck_return_pairs_distinct_posts", "lost_post_id <> found_post_id")
        batch.alter_column("lost_post_id", existing_type=sa.Uuid(), nullable=False)
        batch.alter_column("found_post_id", existing_type=sa.Uuid(), nullable=False)
