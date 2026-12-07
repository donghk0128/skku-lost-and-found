"""Ambiguous upload responses leave durable cleanup work."""

import os
import subprocess
import sys
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from test_posts_api import api_client, create_author, post_payload
from app.core.errors import ApiError
from app.core.security import create_access_token
from app.posts.storage_jobs import StorageCleanupJob, cleanup_next
from app.posts.model import PostImage, now_utc


def test_storage_worker_starts_with_all_relationship_models_registered() -> None:
    script = """\
from app.posts.storage_worker import SessionLocal, cleanup_next
from app.core.database import Base, engine
Base.metadata.create_all(engine)
with SessionLocal() as db:
    assert cleanup_next(db) is False
"""
    env = {
        **os.environ,
        "DATABASE_URL": "sqlite+pysqlite:///:memory:",
        "JWT_SECRET_KEY": "test-secret-key-that-is-long-enough",
        "GEMINI_API_KEY": "",
    }
    result = subprocess.run([sys.executable, "-c", script], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr


def test_timed_out_upload_is_cleaned_up(api_client, monkeypatch):
    client, engine = api_client
    author = create_author(engine)
    headers = {"Authorization": f"Bearer {create_access_token(author)}"}
    post = client.post("/api/v1/posts", headers=headers, json=post_payload()).json()
    files = {}

    class AmbiguousStorage:
        def upload(self, key, content, content_type):
            files[key] = content
            raise ApiError(502, "storage_unavailable", "response timed out")

        def delete(self, key):
            raise ApiError(502, "storage_unavailable", "response timed out")

    monkeypatch.setattr("app.posts.service.get_post_image_storage", AmbiguousStorage)
    response = client.post(f"/api/v1/posts/{post['id']}/images", headers=headers,
                           files={"file": ("photo.png", b"\x89PNG\r\n\x1a\nbytes", "image/png")})
    assert response.status_code == 502
    with Session(engine) as db:
        job = db.scalar(select(StorageCleanupJob))
        assert job is not None and job.storage_key in files
        assert db.scalar(select(PostImage.id)) is None
        job.ready_at = now_utc() - timedelta(seconds=1)
        db.commit()

    class CleanupStorage:
        def __init__(self, namespace):
            assert namespace == "posts"

        def delete(self, key):
            files.pop(key, None)

    monkeypatch.setattr("app.posts.storage_jobs.SupabaseImageStorage", CleanupStorage)
    with Session(engine) as db:
        assert cleanup_next(db)
        assert db.scalar(select(StorageCleanupJob)) is None
    assert not files
