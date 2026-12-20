"""Durable deletion work for unreferenced uploads and withdrawn accounts."""

import logging
import uuid
from datetime import datetime, timedelta

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String, UniqueConstraint, select
from sqlalchemy.orm import Mapped, Session, mapped_column
from sqlalchemy.types import Uuid

from app.chat.model import ChatMessageImage
from app.core.database import Base
from app.core.errors import ApiError
from app.posts.model import PostImage, now_utc
from app.posts.storage import SupabaseImageStorage

logger = logging.getLogger(__name__)


class StorageCleanupJob(Base):
    __tablename__ = "storage_cleanup_jobs"
    __table_args__ = (
        UniqueConstraint("namespace", "storage_key", name="uq_storage_cleanup_object"),
        CheckConstraint("namespace IN ('posts', 'chat')", name="ck_storage_cleanup_namespace"),
        Index("ix_storage_cleanup_jobs_ready", "ready_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    namespace: Mapped[str] = mapped_column(String(5), nullable=False)
    storage_key: Mapped[str] = mapped_column(String(255), nullable=False)
    attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    ready_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=now_utc)


def stage_uploads(db: Session, namespace: str, storage_keys: list[str]) -> list[StorageCleanupJob]:
    # The job is committed before the network request. An ambiguous response can
    # leave an object, but it cannot leave an untracked object indefinitely.
    jobs = [StorageCleanupJob(namespace=namespace, storage_key=key,
                              ready_at=now_utc() + timedelta(minutes=10)) for key in storage_keys]
    db.add_all(jobs)
    db.commit()
    return jobs


def stage_upload(db: Session, namespace: str, storage_key: str) -> StorageCleanupJob:
    return stage_uploads(db, namespace, [storage_key])[0]


def queue_deletion(db: Session, namespace: str, storage_key: str) -> None:
    db.add(StorageCleanupJob(namespace=namespace, storage_key=storage_key))


def cleanup_next(db: Session) -> bool:
    job = db.scalar(select(StorageCleanupJob).where(StorageCleanupJob.ready_at <= now_utc())
                    .order_by(StorageCleanupJob.ready_at, StorageCleanupJob.id).limit(1)
                    .with_for_update(skip_locked=True))
    if job is None:
        db.rollback()
        return False
    model = PostImage if job.namespace == "posts" else ChatMessageImage
    if db.scalar(select(model.id).where(model.storage_key == job.storage_key).limit(1)) is not None:
        db.delete(job)
        db.commit()
        return True
    try:
        SupabaseImageStorage(job.namespace).delete(job.storage_key)
    except ApiError:
        job.attempts += 1
        job.ready_at = now_utc() + timedelta(seconds=min(3600, 10 * 2 ** min(job.attempts, 8)))
        db.commit()
        logger.warning("Storage cleanup failed; retry scheduled")
        return True
    db.delete(job)
    db.commit()
    return True
