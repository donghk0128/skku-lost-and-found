"""Keep return request and approval bubbles with their selected post links."""

from alembic import op
import sqlalchemy as sa


revision = "0023_return_message_post_links"
down_revision = "0022_chat_system_messages"
branch_labels = None
depends_on = None

OLD_PAYLOAD = (
    "(message_type = 'TEXT' AND content IS NOT NULL AND length(trim(content)) BETWEEN 1 AND 2000) OR "
    "(message_type = 'IMAGE' AND (content IS NULL OR length(trim(content)) BETWEEN 1 AND 2000)) OR "
    "(message_type = 'SYSTEM' AND content IN "
    "('RETURN_APPROVED', 'RETURN_REJECTED', 'RETURN_CANCELLED', 'USER_LEFT'))"
)
NEW_PAYLOAD = OLD_PAYLOAD.replace(
    "'RETURN_APPROVED',",
    "'RETURN_REQUESTED', 'RETURN_APPROVAL_SENT', 'RETURN_APPROVED',",
)


def upgrade():
    with op.batch_alter_table("chat_messages") as batch:
        batch.add_column(sa.Column("linked_post_id", sa.Uuid(), nullable=True))
        batch.add_column(sa.Column("linked_post_title", sa.String(100), nullable=True))
        batch.drop_constraint("ck_chat_messages_payload", type_="check")
        batch.create_check_constraint("ck_chat_messages_payload", NEW_PAYLOAD)


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text(
        "SELECT 1 FROM chat_messages WHERE content IN ('RETURN_REQUESTED', 'RETURN_APPROVAL_SENT') LIMIT 1"
    )).first():
        raise RuntimeError("Return request and approval bubbles must be removed before downgrade")
    with op.batch_alter_table("chat_messages") as batch:
        batch.drop_constraint("ck_chat_messages_payload", type_="check")
        batch.create_check_constraint("ck_chat_messages_payload", OLD_PAYLOAD)
        batch.drop_column("linked_post_title")
        batch.drop_column("linked_post_id")
