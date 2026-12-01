"""Legacy image cleanup keeps text and rejects stale dry-run counts."""

from sqlalchemy import text
import pytest

from test_chat_api import chat
from test_posts_api import api_client
from app.posts.storage import LocalPostImageStorage
from scripts.discard_legacy_images import discard


PNG = b"\x89PNG\r\n\x1a\nlegacy-test"


def test_discard_legacy_images(chat, monkeypatch, tmp_path):
    client, engine, _, headers, post_id, room_id = chat
    posts = LocalPostImageStorage(tmp_path / "posts")
    chats = LocalPostImageStorage(tmp_path / "chats")
    monkeypatch.setattr("app.posts.service.get_post_image_storage", lambda: posts)
    monkeypatch.setattr("app.chat.service.get_chat_image_storage", lambda: chats)
    monkeypatch.setattr("app.chat.router.get_chat_image_storage", lambda: chats)

    assert client.post(f"/api/v1/posts/{post_id}/images", headers=headers[0],
                       files={"file": ("one.png", PNG, "image/png")}).status_code == 201
    image_path = f"/api/v1/chat/rooms/{room_id}/images"
    assert client.post(image_path, headers=headers[1], files={"file": ("one.png", PNG, "image/png")}).status_code == 201
    assert client.post(image_path, headers=headers[1], data={"content": "keep this"},
                       files={"file": ("two.png", PNG, "image/png")}).status_code == 201

    counts = discard(engine, apply=False)
    assert counts == {"post_images": 1, "chat_images": 2,
                      "image_messages_with_text": 1, "image_messages_without_text": 1}
    with pytest.raises(ValueError):
        discard(engine, apply=True, expected_post_images=0, expected_chat_images=2)
    discard(engine, apply=True, expected_post_images=1, expected_chat_images=2)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT count(*) FROM post_images")) == 0
        assert connection.scalar(text("SELECT count(*) FROM chat_message_images")) == 0
        assert connection.scalar(text("SELECT count(*) FROM chat_messages WHERE message_type = 'IMAGE'")) == 0
        assert connection.scalar(text("SELECT count(*) FROM chat_messages WHERE message_type = 'TEXT' AND content = 'keep this'")) == 1
        assert connection.scalar(text("SELECT count(*) FROM chat_messages WHERE message_type = 'TEXT' AND content = '이전 사진은 보관되지 않습니다.'")) == 1
    sent = client.post(f"/api/v1/chat/rooms/{room_id}/messages", headers=headers[1], json={"content": "next"})
    assert sent.status_code == 201 and sent.json()["sequence"] == 3
    page = client.get(f"/api/v1/chat/rooms/{room_id}/messages", headers=headers[0]).json()
    assert [item["sequence"] for item in page["items"]] == [1, 2, 3]
