"""Delete rooms everyone left while retaining confirmed return records.

Revision ID: 0025_delete_abandoned_chats
Revises: 0024_post_location_ids
"""

from uuid import uuid4

from alembic import op
import sqlalchemy as sa

revision = "0025_delete_abandoned_chats"
down_revision = "0024_post_location_ids"
branch_labels = None
depends_on = None


def upgrade():
    connection = op.get_bind()
    foreign_key = next(fk for fk in sa.inspect(connection).get_foreign_keys("return_pairs")
                       if fk["constrained_columns"] == ["room_id"])
    with op.batch_alter_table("return_pairs", naming_convention={"fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s"}) as batch:
        batch.drop_constraint(foreign_key["name"] or "fk_return_pairs_room_id_chat_rooms", type_="foreignkey")
        batch.alter_column("room_id", existing_type=sa.Uuid(), nullable=True)
        batch.create_foreign_key("fk_return_pairs_room_id_chat_rooms", "chat_rooms", ["room_id"], ["id"], ondelete="SET NULL")
        batch.create_check_constraint("ck_return_pairs_retained_confirmation", "room_id IS NOT NULL OR status = 'CONFIRMED'")

    # Existing hidden rooms must also release their (post_id, requester_id) slot.
    metadata = sa.MetaData()
    tables = {name: sa.Table(name, metadata, autoload_with=connection) for name in (
        "chat_rooms", "chat_room_members", "chat_messages", "chat_message_images",
        "return_pairs", "chat_push_notifications", "chat_push_deliveries", "storage_cleanup_jobs",
    )}
    rooms, members = tables["chat_rooms"], tables["chat_room_members"]
    abandoned = list(connection.scalars(sa.select(rooms.c.id).where(
        rooms.c.status == "CLOSED",
        ~sa.select(members.c.room_id).where(members.c.room_id == rooms.c.id, members.c.is_hidden.is_(False)).exists(),
    )))
    if not abandoned:
        return
    messages, images, pairs = (tables[name] for name in ("chat_messages", "chat_message_images", "return_pairs"))
    notifications, deliveries, jobs = (tables[name] for name in ("chat_push_notifications", "chat_push_deliveries", "storage_cleanup_jobs"))
    message_ids = sa.select(messages.c.id).where(messages.c.room_id.in_(abandoned))
    for key in connection.scalars(sa.select(images.c.storage_key).where(images.c.message_id.in_(message_ids))):
        if connection.scalar(sa.select(jobs.c.id).where(jobs.c.namespace == "chat", jobs.c.storage_key == key)) is None:
            connection.execute(jobs.insert().values(id=uuid4().hex, namespace="chat", storage_key=key,
                                                   attempts=0, ready_at=sa.func.now(), created_at=sa.func.now()))
    notification_ids = sa.select(notifications.c.id).where(notifications.c.room_id.in_(abandoned))
    connection.execute(deliveries.delete().where(deliveries.c.notification_id.in_(notification_ids)))
    connection.execute(notifications.delete().where(notifications.c.room_id.in_(abandoned)))
    connection.execute(pairs.delete().where(pairs.c.room_id.in_(abandoned), pairs.c.status == "PENDING"))
    connection.execute(pairs.update().where(pairs.c.room_id.in_(abandoned)).values(room_id=None))
    connection.execute(images.delete().where(images.c.message_id.in_(message_ids)))
    connection.execute(messages.delete().where(messages.c.room_id.in_(abandoned)))
    connection.execute(members.delete().where(members.c.room_id.in_(abandoned)))
    connection.execute(rooms.delete().where(rooms.c.id.in_(abandoned)))


def downgrade():
    if op.get_bind().scalar(sa.text("SELECT count(*) FROM return_pairs WHERE room_id IS NULL")):
        raise RuntimeError("Cannot downgrade while confirmed returns outlive their deleted rooms.")
    with op.batch_alter_table("return_pairs") as batch:
        batch.drop_constraint("ck_return_pairs_retained_confirmation", type_="check")
        batch.drop_constraint("fk_return_pairs_room_id_chat_rooms", type_="foreignkey")
        batch.alter_column("room_id", existing_type=sa.Uuid(), nullable=False)
        batch.create_foreign_key("fk_return_pairs_room_id_chat_rooms", "chat_rooms", ["room_id"], ["id"], ondelete="CASCADE")
