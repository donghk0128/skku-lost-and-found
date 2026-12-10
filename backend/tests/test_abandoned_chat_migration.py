"""Upgrade existing hidden rooms without losing confirmed return labels."""

from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from uuid import UUID

import pytest
import sqlalchemy as sa
from sqlalchemy.orm import Session
from alembic.migration import MigrationContext
from alembic.operations import Operations

from test_posts_api import api_client
from test_chat_api import chat
from app.chat.model import ChatMessageImage, ChatRoom, ChatRoomMember, ReturnPair
from app.posts.storage_jobs import StorageCleanupJob


def migration():
    path = Path(__file__).parents[1] / "alembic/versions/0025_delete_abandoned_chats.py"
    spec = spec_from_file_location("abandoned_chat_migration", path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_empty_migration_roundtrip_preserves_room_reference(api_client):
    _, engine = api_client
    module = migration()
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            module.downgrade()
            assert not next(c for c in sa.inspect(connection).get_columns("return_pairs") if c["name"] == "room_id")["nullable"]
            module.upgrade()
            assert next(c for c in sa.inspect(connection).get_columns("return_pairs") if c["name"] == "room_id")["nullable"]
            fk = next(fk for fk in sa.inspect(connection).get_foreign_keys("return_pairs") if fk["constrained_columns"] == ["room_id"])
            assert fk["options"]["ondelete"] == "SET NULL"
            module.downgrade()


@pytest.mark.parametrize("confirmed", [False, True])
def test_upgrade_removes_only_fully_hidden_rooms_and_retains_confirmation(chat, monkeypatch, tmp_path, confirmed):
    from app.posts.storage import LocalPostImageStorage
    monkeypatch.setattr("app.chat.service.get_chat_image_storage", lambda: LocalPostImageStorage(tmp_path))
    client, engine, _, headers, post, room = chat
    module = migration()
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            module.downgrade()
    path = f"/api/v1/chat/rooms/{room}"
    retained = client.post("/api/v1/chat/rooms", headers=headers[2], json={"post_id": post}).json()["id"]
    active = client.post("/api/v1/chat/rooms", headers=headers[3], json={"post_id": post}).json()["id"]
    assert client.post(f"/api/v1/chat/rooms/{retained}/close", headers=headers[2], json={"reason": "GENERAL"}).status_code == 200
    assert client.post(path + "/images", headers=headers[1], files={"file": ("x.png", b"\x89PNG\r\n\x1a\nphoto", "image/png")}).status_code == 201
    assert client.post(path + "/return-pair", headers=headers[1], json={}).status_code == 200
    if confirmed:
        assert client.post(path + "/return-pair/confirm", headers=headers[0], json={}).status_code == 200
    # This is the legacy state: both members hidden but all room data still exists.
    with Session(engine) as db:
        old_room = db.get(ChatRoom, UUID(room))
        old_room.status, old_room.close_reason = "CLOSED", "GENERAL"
        from app.posts.model import now_utc
        old_room.closed_at = now_utc()
        for member in db.scalars(sa.select(ChatRoomMember).where(ChatRoomMember.room_id == UUID(room))):
            member.is_hidden = True
        image_key = db.scalar(sa.select(ChatMessageImage.storage_key))
        pair_id = db.scalar(sa.select(ReturnPair.id))
        db.commit()
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            module.upgrade()
    with Session(engine) as db:
        assert db.get(ChatRoom, UUID(room)) is None
        assert db.get(ChatRoom, UUID(retained)).status == "CLOSED"
        assert db.get(ChatRoom, UUID(active)).status == "ACTIVE"
        assert db.scalar(sa.select(sa.func.count()).select_from(ChatMessageImage)) == 0
        assert db.scalar(sa.select(StorageCleanupJob.storage_key)) == image_key
        pair = db.get(ReturnPair, pair_id)
        if confirmed:
            assert pair.room_id is None and pair.status == "CONFIRMED"
        else:
            assert pair is None
    with engine.begin() as connection:
        with Operations.context(MigrationContext.configure(connection)):
            if confirmed:
                with pytest.raises(RuntimeError, match="confirmed returns"):
                    module.downgrade()
            else:
                module.downgrade()
