"""The canonical location ID migration remains reversible when text or coordinates exist."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import uuid4

from alembic.migration import MigrationContext
from alembic.operations import Operations
from alembic.config import Config
from alembic.script import ScriptDirectory
import pytest
import sqlalchemy as sa


def load_migration():
    path = Path(__file__).parents[1] / "alembic/versions/0024_post_location_ids.py"
    spec = spec_from_file_location("post_location_ids_migration", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_location_id_column_index_and_downgrade_guard():
    engine = sa.create_engine("sqlite+pysqlite:///:memory:")
    metadata = sa.MetaData()
    locations = sa.Table(
        "post_locations",
        metadata,
        sa.Column("post_id", sa.Uuid(), primary_key=True),
        sa.Column("position", sa.SmallInteger(), primary_key=True),
        sa.Column("location_text", sa.String(255)),
        sa.Column("latitude", sa.Numeric(9, 6)),
        sa.Column("longitude", sa.Numeric(9, 6)),
        sa.CheckConstraint(
            "location_text IS NOT NULL OR latitude IS NOT NULL",
            name="ck_post_locations_not_empty",
        ),
    )
    with engine.begin() as connection:
        metadata.create_all(connection)
        migration = load_migration()
        with Operations.context(MigrationContext.configure(connection)):
            migration.upgrade()
            columns = {column["name"] for column in sa.inspect(connection).get_columns("post_locations")}
            assert "location_id" in columns
            assert {index["name"] for index in sa.inspect(connection).get_indexes("post_locations")} == {
                "ix_post_locations_location_id"
            }
            migrated = sa.Table(
                "post_locations", sa.MetaData(),
                sa.Column("post_id", sa.Uuid(), primary_key=True),
                autoload_with=connection,
            )
            connection.execute(migrated.insert().values(
                post_id=uuid4(), position=0, location_id="nsc_samsung_library",
            ))
            with pytest.raises(RuntimeError, match="only by location_id"):
                migration.downgrade()
            connection.execute(migrated.update().values(location_text="디도"))
            migration.downgrade()
            assert "location_id" not in {
                column["name"] for column in sa.inspect(connection).get_columns("post_locations")
            }
    engine.dispose()


def test_location_migration_is_the_only_head_after_the_existing_chat_revisions():
    config = Config()
    config.set_main_option("script_location", str(Path(__file__).parents[1] / "alembic"))
    script = ScriptDirectory.from_config(config)
    assert script.get_heads() == ["0025_delete_abandoned_chats"]
    revisions = list(script.iterate_revisions("head", "0020_storage_cleanup_jobs"))
    assert [revision.revision for revision in revisions] == [
        "0025_delete_abandoned_chats",
        "0024_post_location_ids",
        "0023_return_message_post_links",
        "0022_chat_system_messages",
        "0021_return_requests_keep_chats",
    ]
