"""Store canonical campus IDs beside user-entered location text.

Revision ID: 0024_post_location_ids
Revises: 0023_return_message_post_links
"""

from alembic import op
import sqlalchemy as sa


revision = "0024_post_location_ids"
down_revision = "0023_return_message_post_links"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("post_locations") as batch:
        batch.drop_constraint("ck_post_locations_not_empty", type_="check")
        batch.add_column(sa.Column("location_id", sa.String(100), nullable=True))
        batch.create_check_constraint(
            "ck_post_locations_not_empty",
            "location_id IS NOT NULL OR location_text IS NOT NULL OR latitude IS NOT NULL",
        )
        batch.create_index("ix_post_locations_location_id", ["location_id"])


def downgrade() -> None:
    if op.get_bind().scalar(sa.text(
        "SELECT count(*) FROM post_locations "
        "WHERE location_id IS NOT NULL AND location_text IS NULL AND latitude IS NULL"
    )):
        raise RuntimeError("Cannot downgrade: some locations exist only by location_id.")
    with op.batch_alter_table("post_locations") as batch:
        batch.drop_index("ix_post_locations_location_id")
        batch.drop_constraint("ck_post_locations_not_empty", type_="check")
        batch.drop_column("location_id")
        batch.create_check_constraint(
            "ck_post_locations_not_empty",
            "location_text IS NOT NULL OR latitude IS NOT NULL",
        )
