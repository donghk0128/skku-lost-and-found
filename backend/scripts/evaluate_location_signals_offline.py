"""Deterministic location challenge set; no database, Gemini call, or real-user labels.

Run from backend: python -m scripts.evaluate_location_signals_offline
"""

import json
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID

from app.matching.ranking import ALGORITHM_VERSION, COLOR_CONFLICT_PENALTY, RULE_WEIGHT, SEMANTIC_WEIGHT, rank_candidates
from app.matching.scoring import LOCATION_WEIGHT, _v6_location_score, rule_signals
from app.posts.model import Post, PostLocation
from app.users.model import User  # noqa: F401 - register Post.author relationship


LIBRARY = "hssc_central_library"
STUDENT = "hssc_student_center"
BUSINESS = "hssc_business_school"
# Each case has a known positive and a plausible negative. Identical semantic
# scores isolate the place signal; these are behavioral probes, not accuracy data.
CASES = [
    ("id_only", [(LIBRARY, None, None, None)],
     [(LIBRARY, None, None, None)], [(STUDENT, None, None, None)]),
    ("same_floor", [(LIBRARY, "3층 소파", None, None)],
     [(LIBRARY, "3 층 라운지", None, None)], [(LIBRARY, "4층 소파", None, None)]),
    ("id_vs_near_pin", [(LIBRARY, None, 37.5, 127.5)],
     [(LIBRARY, None, 37.501, 127.5)], [(STUDENT, None, 37.5, 127.5)]),
    ("near_pin_diff_id", [(LIBRARY, None, 37.5, 127.5)],
     [(STUDENT, None, 37.5001, 127.5)], [(BUSINESS, None, 37.6, 127.5)]),
    ("legacy_pin", [(None, "도서관", 37.5, 127.5)],
     [(None, "도서관", 37.5001, 127.5)], [(None, "다른 곳", 37.6, 127.5)]),
    ("secondary_place", [(STUDENT, None, None, None), (LIBRARY, "3층", None, None)],
     [(LIBRARY, "3층", None, None)], [(BUSINESS, None, None, None)]),
    ("nearby_other_id_can_be_true", [(LIBRARY, None, 37.5, 127.5)],
     [(STUDENT, None, 37.5, 127.5)], [(LIBRARY, None, 37.55, 127.5)]),
]


def make_post(kind: str, number: int, rows: list[tuple]) -> Post:
    when = datetime(2026, 12, 1, tzinfo=timezone.utc)
    post = Post(
        id=UUID(int=number), post_type=kind, title="검은 지갑",
        description="카드가 들어 있습니다", category_id=1,
        event_start_at=when, event_end_at=when, created_at=when,
    )
    post.locations = [
        PostLocation(
            position=index, location_id=location_id, location_text=detail,
            latitude=Decimal(str(lat)) if lat is not None else None,
            longitude=Decimal(str(lon)) if lon is not None else None,
        )
        for index, (location_id, detail, lat, lon) in enumerate(rows)
    ]
    return post


def v6_score(source: Post, candidate: Post, semantic: float) -> float:
    current = rule_signals(source, candidate)
    old_location, old_distance = _v6_location_score(source, candidate)
    old_rule = current.score - LOCATION_WEIGHT * current.location + LOCATION_WEIGHT * old_location
    if old_distance is None and old_location == 0:
        old_rule /= 1 - LOCATION_WEIGHT
    return max(
        0.0, RULE_WEIGHT * old_rule + SEMANTIC_WEIGHT * semantic
        - (COLOR_CONFLICT_PENALTY if current.color_conflict else 0),
    )


def evaluate() -> dict:
    rows = []
    for index, (name, source_rows, positive_rows, negative_rows) in enumerate(CASES, start=1):
        source = make_post("LOST", index * 10 + 1, source_rows)
        positive = make_post("FOUND", index * 10 + 2, positive_rows)
        negative = make_post("FOUND", index * 10 + 3, negative_rows)
        candidates = [positive, negative]
        baseline = sorted(candidates, key=lambda post: (v6_score(source, post, 0.8), post.created_at, str(post.id)), reverse=True)
        proposed = rank_candidates(source, candidates, {positive.id: 0.8, negative.id: 0.8})
        rows.append({
            "case": name,
            "reconstructed_v6_positive_rank": 1 if baseline[0].id == positive.id else 2,
            "current_positive_rank": 1 if proposed[0].post.id == positive.id else 2,
        })
    return {
        "algorithm_version": ALGORITHM_VERSION,
        "comparison_note": "The v6 baseline reconstructs location scoring using current shared signals; it is not an exact historical replay.",
        "dataset": "7 hand-constructed behavioral cases, 2 candidates each; identical semantic scores",
        "reconstructed_v6_recall_at_1": sum(row["reconstructed_v6_positive_rank"] == 1 for row in rows) / len(rows),
        "current_recall_at_1": sum(row["current_positive_rank"] == 1 for row in rows) / len(rows),
        "reconstructed_v6_mrr": sum(1 / row["reconstructed_v6_positive_rank"] for row in rows) / len(rows),
        "current_mrr": sum(1 / row["current_positive_rank"] for row in rows) / len(rows),
        "cases": rows,
    }


if __name__ == "__main__":
    print(json.dumps(evaluate(), ensure_ascii=False, indent=2))
