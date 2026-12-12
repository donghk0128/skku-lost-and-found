"""Persistent per-user limits for paid AI work."""

from datetime import datetime, timezone
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ApiError
from app.events.model import EventLog


IMAGE_EVENT = "ai_image_submitted"
SEOUL = ZoneInfo("Asia/Seoul")


def consume_daily_image_quota(
    db: Session,
    user_id: UUID,
    image_count: int,
    limit: int,
    *,
    now: datetime | None = None,
) -> int:
    """Record validated image attempts and return today's remaining allowance."""

    local_now = (now or datetime.now(SEOUL)).astimezone(SEOUL)
    received_at = local_now.astimezone(timezone.utc)
    day_start = local_now.replace(hour=0, minute=0, second=0, microsecond=0).astimezone(
        timezone.utc
    )
    # ponytail: the process-local user request lock serializes this count/write;
    # replace it with an atomic database counter when running multiple API workers.
    used = db.scalar(
        select(func.count())
        .select_from(EventLog)
        .where(
            EventLog.user_id == user_id,
            EventLog.event_type == IMAGE_EVENT,
            EventLog.received_at >= day_start,
        )
    ) or 0
    if used + image_count > limit:
        raise ApiError(
            429,
            "ai_daily_image_quota_exceeded",
            f"하루 AI 사진 분석 한도는 {limit}장입니다. 내일 다시 시도해 주세요.",
        )

    db.add_all(
        EventLog(
            id=uuid4(),
            user_id=user_id,
            event_type=IMAGE_EVENT,
            occurred_at=received_at,
            received_at=received_at,
            properties={},
        )
        for _ in range(image_count)
    )
    db.commit()
    return limit - used - image_count
