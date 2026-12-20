"""System notices survive schema upgrade without changing earlier messages."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_system_message_migration_roundtrip():
    path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0022_chat_system_messages.py"
    spec = spec_from_file_location("chat_system_migration", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    engine = sa.create_engine("sqlite+pysqlite:///:memory:")
    metadata = sa.MetaData()
    messages = sa.Table("chat_messages", metadata,
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("sender_id", sa.Uuid(), nullable=True),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("message_type", sa.String(5), nullable=False),
        sa.Column("content", sa.Text()),
        sa.CheckConstraint(
            "(message_type = 'TEXT' AND content IS NOT NULL AND length(trim(content)) BETWEEN 1 AND 2000) OR "
            "(message_type = 'IMAGE' AND (content IS NULL OR length(trim(content)) BETWEEN 1 AND 2000))",
            name="ck_chat_messages_payload",
        ),
    )
    metadata.create_all(engine)
    room_id, actor_id = uuid4(), uuid4()
    with engine.begin() as connection:
        connection.execute(messages.insert().values(id=uuid4(), room_id=room_id,
            sender_id=actor_id, sequence=1, message_type="TEXT", content="hello"))
        with Operations.context(MigrationContext.configure(connection)):
            module.upgrade()
            assert sa.inspect(connection).get_columns("chat_messages")[4]["type"].length == 6
            system_id = uuid4()
            connection.execute(messages.insert().values(id=system_id, room_id=room_id,
                sender_id=actor_id, sequence=2, message_type="SYSTEM", content="USER_LEFT"))
            with pytest.raises(RuntimeError):
                module.downgrade()
            connection.execute(messages.delete().where(messages.c.id == system_id))
            module.downgrade()
            assert sa.inspect(connection).get_columns("chat_messages")[4]["type"].length == 5
    engine.dispose()
