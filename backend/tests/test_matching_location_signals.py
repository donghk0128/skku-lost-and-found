"""Location-ID comparisons use one location pair without double-counting place details."""

from datetime import datetime, timezone
from decimal import Decimal
from uuid import uuid4

import pytest

from app.matching.ranking import rank_candidates
from app.matching.scoring import _v6_location_score, rule_signals
from app.posts.model import Post, PostLocation
from app.users.model import User  # noqa: F401 - register Post.author relationship
from scripts.evaluate_matching import v6_rule_score


def post(kind: str, *locations: tuple[str | None, str | None, float | None, float | None]) -> Post:
    when = datetime(2026, 12, 1, tzinfo=timezone.utc)
    result = Post(
        id=uuid4(), post_type=kind, title="검은 지갑", description="카드가 들어 있습니다",
        category_id=1, event_start_at=when, event_end_at=when, created_at=when,
    )
    result.locations = [
        PostLocation(
            position=index, location_id=location_id, location_text=detail,
            latitude=Decimal(str(lat)) if lat is not None else None,
            longitude=Decimal(str(lon)) if lon is not None else None,
        )
        for index, (location_id, detail, lat, lon) in enumerate(locations)
    ]
    return result


def test_same_id_beats_nearby_different_id_without_double_counting() -> None:
    source = post("LOST", ("hssc_central_library", None, 37.5, 127.5))
    same = post("FOUND", ("hssc_central_library", None, 37.51, 127.51))
    other = post("FOUND", ("hssc_student_center", None, 37.5, 127.5))

    assert rule_signals(source, same).location > rule_signals(source, other).location
    assert 0 < rule_signals(source, other).location < 0.78
    assert rank_candidates(source, [other, same], {same.id: 0.8, other.id: 0.8})[0].post.id == same.id
    assert rule_signals(source, same).location <= 1


def test_floor_and_specific_detail_are_bonuses_not_conflict_penalties() -> None:
    source = post("LOST", ("hssc_central_library", "지하 1층 301호", None, None))
    same_floor_room = post("FOUND", ("hssc_central_library", "B1 301호", None, None))
    other_floor = post("FOUND", ("hssc_central_library", "2층 301호", None, None))
    missing_detail = post("FOUND", ("hssc_central_library", None, None, None))

    assert rule_signals(source, same_floor_room).location > rule_signals(source, other_floor).location
    assert rule_signals(source, other_floor).location >= rule_signals(source, missing_detail).location
    assert rule_signals(source, missing_detail).location == pytest.approx(0.78)


def test_english_floor_and_room_details_match_korean_formats() -> None:
    source = post("LOST", ("hssc_central_library", "3rd floor Room 301", None, None))
    same = post("FOUND", ("hssc_central_library", "3F 301호", None, None))
    different_floor = post("FOUND", ("hssc_central_library", "2nd floor Room 301", None, None))
    different_room = post("FOUND", ("hssc_central_library", "3rd floor Room 302", None, None))

    assert rule_signals(source, same).location > rule_signals(source, different_floor).location
    assert rule_signals(source, same).location > rule_signals(source, different_room).location
    assert rule_signals(source, same).location == pytest.approx(0.90)


def test_generic_detail_is_only_a_small_tiebreaker() -> None:
    source = post("LOST", ("hssc_central_library", "3층 소파", None, None))
    same = post("FOUND", ("hssc_central_library", "3층 소파", None, None))
    floor_only = post("FOUND", ("hssc_central_library", "3층", None, None))
    assert rule_signals(source, same).location - rule_signals(source, floor_only).location == pytest.approx(0.03)


def test_multiple_locations_do_not_combine_id_and_floor_from_different_rows() -> None:
    source = post(
        "LOST", ("hssc_central_library", "3층", None, None),
        ("hssc_student_center", "2층", None, None),
    )
    candidate = post(
        "FOUND", ("hssc_central_library", "2층", None, None),
        ("hssc_business_school", "3층", None, None),
    )
    assert rule_signals(source, candidate).location == pytest.approx(0.78)


def test_old_posts_keep_v6_and_one_id_missing_can_use_coordinates() -> None:
    old_source = post("LOST", (None, "도서관 3층", 37.5, 127.5))
    old_candidate = post("FOUND", (None, "도서관 3층", 37.5, 127.5))
    assert rule_signals(old_source, old_candidate).location == _v6_location_score(old_source, old_candidate)[0]
    with_id = post("FOUND", ("hssc_central_library", "3층", 37.5, 127.5))
    assert rule_signals(old_source, with_id).location == pytest.approx(1.0)


def test_id_only_posts_gain_a_ranking_signal_over_v6() -> None:
    source = post("LOST", ("hssc_central_library", None, None, None))
    positive = post("FOUND", ("hssc_central_library", None, None, None))
    negative = post("FOUND", ("hssc_student_center", None, None, None))
    assert _v6_location_score(source, positive)[0] == 0
    assert rule_signals(source, positive).location > rule_signals(source, negative).location
    assert v6_rule_score(source, positive, rule_signals(source, positive)) == pytest.approx(
        v6_rule_score(source, negative, rule_signals(source, negative))
    )
    assert rank_candidates(source, [negative, positive], {positive.id: 0.8, negative.id: 0.8})[0].post.id == positive.id
