"""A later discovery remains plausible; discovery before loss is unlikely."""

from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest

from app.matching.scoring import rule_signals
from app.posts.model import Post
from app.users.model import User  # noqa: F401 - register Post.author relationship


def _post(kind: str, start: datetime, end: datetime | None = None) -> Post:
    return Post(
        id=uuid4(), post_type=kind, title="이어폰", description="검은 이어폰",
        category_id=1, event_start_at=start, event_end_at=end or start,
    )


def test_later_found_post_decays_slowly_in_either_query_direction() -> None:
    lost_at = datetime(2026, 12, 1, tzinfo=timezone.utc)
    lost = _post("LOST", lost_at)
    found = _post("FOUND", lost_at + timedelta(days=3))

    forward = rule_signals(lost, found)
    reverse = rule_signals(found, lost)
    assert forward.time == pytest.approx(0.651439, abs=1e-6)
    assert reverse.time == pytest.approx(forward.time)
    assert forward.time_gap_hours == 72


def test_found_before_loss_is_strongly_discounted_but_not_removed() -> None:
    lost_at = datetime(2026, 12, 3, tzinfo=timezone.utc)
    lost = _post("LOST", lost_at)
    found = _post("FOUND", lost_at - timedelta(days=2))

    signals = rule_signals(lost, found)
    assert signals.time == pytest.approx(0.018316, abs=1e-6)
    assert signals.ranking_score > 0


def test_overlapping_ranges_still_receive_full_time_score() -> None:
    lost_at = datetime(2026, 12, 1, tzinfo=timezone.utc)
    lost = _post("LOST", lost_at, lost_at + timedelta(hours=5))
    found = _post("FOUND", lost_at + timedelta(hours=3))

    assert rule_signals(lost, found).time == 1.0
