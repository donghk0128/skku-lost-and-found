"""Return bubbles retain their selected post across the database upgrade."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_return_message_migration_roundtrip():
    path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0023_return_message_post_links.py"
    spec = spec_from_file_location("return_message_migration", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    engine = sa.create_engine("sqlite+pysqlite:///:memory:")
    metadata = sa.MetaData()
    sa.Table("chat_messages", metadata,
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=True),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("message_type", sa.String(6), nullable=False),
        sa.Column("content", sa.Text()),
        sa.CheckConstraint(module.OLD_PAYLOAD, name="ck_chat_messages_payload"),
    )
    metadata.create_all(engine)
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            module.upgrade()
            messages = sa.Table("chat_messages", sa.MetaData(), autoload_with=connection)
            message_id = uuid4().hex
            post_id = uuid4().hex
            connection.execute(messages.insert().values(
                id=message_id, room_id=uuid4().hex, sender_id=uuid4().hex, sequence=1,
                message_type="SYSTEM", content="RETURN_REQUESTED",
                linked_post_id=post_id, linked_post_title="습득한 지갑",
            ))
            stored = connection.execute(sa.select(messages.c.linked_post_id, messages.c.linked_post_title)).one()
            assert stored == (post_id, "습득한 지갑")
            with pytest.raises(RuntimeError):
                module.downgrade()
            connection.execute(messages.delete().where(messages.c.id == message_id))
            module.downgrade()
            assert "linked_post_id" not in {column["name"] for column in sa.inspect(connection).get_columns("chat_messages")}
    engine.dispose()
