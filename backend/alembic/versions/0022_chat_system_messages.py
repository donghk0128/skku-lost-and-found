"""Persist approval, rejection and leave notices in chat history."""

from alembic import op
import sqlalchemy as sa

revision = "0022_chat_system_messages"
down_revision = "0021_return_requests_keep_chats"
branch_labels = None
depends_on = None

OLD_PAYLOAD = (
    "(message_type = 'TEXT' AND content IS NOT NULL AND length(trim(content)) BETWEEN 1 AND 2000) OR "
    "(message_type = 'IMAGE' AND (content IS NULL OR length(trim(content)) BETWEEN 1 AND 2000))"
)
NEW_PAYLOAD = OLD_PAYLOAD + (
    " OR (message_type = 'SYSTEM' AND content IN "
    "('RETURN_APPROVED', 'RETURN_REJECTED', 'RETURN_CANCELLED', 'USER_LEFT'))"
)


def upgrade():
    with op.batch_alter_table("chat_messages") as batch:
        batch.alter_column("message_type", existing_type=sa.String(5), type_=sa.String(6), nullable=False)
        batch.drop_constraint("ck_chat_messages_payload", type_="check")
        batch.create_check_constraint("ck_chat_messages_payload", NEW_PAYLOAD)


def downgrade():
    connection = op.get_bind()
    if connection.execute(sa.text("SELECT 1 FROM chat_messages WHERE message_type = 'SYSTEM' LIMIT 1")).first():
        raise RuntimeError("System notices must be removed before downgrade")
    with op.batch_alter_table("chat_messages") as batch:
        batch.drop_constraint("ck_chat_messages_payload", type_="check")
        batch.create_check_constraint("ck_chat_messages_payload", OLD_PAYLOAD)
        batch.alter_column("message_type", existing_type=sa.String(6), type_=sa.String(5), nullable=False)
