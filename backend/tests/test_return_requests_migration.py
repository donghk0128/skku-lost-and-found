"""The new return request shape preserves old confirmed pairs."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import uuid4

import pytest
import sqlalchemy as sa
from alembic.migration import MigrationContext
from alembic.operations import Operations


def test_optional_second_post_migration_roundtrip():
    path = Path(__file__).resolve().parents[1] / "alembic" / "versions" / "0021_return_requests_keep_chats.py"
    spec = spec_from_file_location("return_request_migration", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    engine = sa.create_engine("sqlite+pysqlite:///:memory:")
    metadata = sa.MetaData()
    pairs = sa.Table("return_pairs", metadata,
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("room_id", sa.Uuid(), nullable=False),
        sa.Column("lost_post_id", sa.Uuid(), nullable=False),
        sa.Column("found_post_id", sa.Uuid(), nullable=False),
        sa.Column("proposed_by_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(9), nullable=False),
        sa.CheckConstraint("lost_post_id <> found_post_id", name="ck_return_pairs_distinct_posts"),
    )
    metadata.create_all(engine)
    original = {"id": uuid4(), "room_id": uuid4(), "lost_post_id": uuid4(),
                "found_post_id": uuid4(), "proposed_by_id": uuid4(), "status": "CONFIRMED"}
    with engine.begin() as connection:
        connection.execute(pairs.insert().values(**original))
        with Operations.context(MigrationContext.configure(connection)):
            module.upgrade()
            columns = {column["name"]: column for column in sa.inspect(connection).get_columns("return_pairs")}
            assert columns["lost_post_id"]["nullable"] and columns["found_post_id"]["nullable"]
            assert connection.execute(sa.select(pairs.c.id)).scalar_one() == original["id"]
            connection.execute(pairs.insert().values(id=uuid4(), room_id=uuid4(),
                lost_post_id=uuid4(), found_post_id=None, proposed_by_id=uuid4(), status="PENDING"))
            with pytest.raises(RuntimeError):
                module.downgrade()
            connection.execute(pairs.delete().where(pairs.c.found_post_id.is_(None)))
            module.downgrade()
            restored = {column["name"]: column for column in sa.inspect(connection).get_columns("return_pairs")}
            assert not restored["lost_post_id"]["nullable"] and not restored["found_post_id"]["nullable"]
    engine.dispose()
