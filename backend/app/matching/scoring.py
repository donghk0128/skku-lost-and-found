"""Deterministic rule signals used alongside optional embedding similarity."""

from math import asin, cos, exp, radians, sin, sqrt
import re
import unicodedata
from dataclasses import dataclass

from app.posts.model import Post
from app.posts.location_directory import location_display_text

TEXT_WEIGHT = 0.15
CATEGORY_WEIGHT = 0.25
TIME_WEIGHT = 0.30
LOCATION_WEIGHT = 0.30
FOUND_AFTER_LOST_DECAY_HOURS = 168
FOUND_BEFORE_LOST_DECAY_HOURS = 12

# Compare explicit colors only when both posts describe the same part of an item.
_COLORS = {
    "black": r"검은색|검정색|검은|검정|까만|블랙|black",
    "white": r"흰색|하얀색|흰|하얀|화이트|white",
    "green": r"초록색|초록|녹색|그린|green",
    "blue": r"파란색|파란|파랑|푸른|청색|블루|blue",
    "red": r"빨간색|빨간|빨강|붉은|적색|레드|red",
    "yellow": r"노란색|노란|노랑|황색|옐로|yellow",
    "pink": r"분홍색|분홍|핑크|pink",
    "purple": r"보라색|보라|퍼플|purple",
    "gray": r"회색|그레이|gray|grey",
    "brown": r"갈색|브라운|brown",
}
_COLOR_WORDS = "|".join(f"(?P<{color}>{pattern})" for color, pattern in _COLORS.items())
_COLOR_COMPONENT = re.compile(
    rf"(?:{_COLOR_WORDS})\s*(?P<part>케이스|(?:phone|airpods?)\s+case\b|case\b|cover\b|스티커|sticker\b|에어팟|airpods?\b|이어폰|earbuds?\b|earphones?\b|헤드폰|headphones?\b|지갑|wallet\b|노트북|laptop\b|가방|bag\b|모자|hat\b|열쇠|keys?\b|우산|umbrella\b|휴대폰|핸드폰|phones?\b|텀블러|tumbler\b)",
    re.IGNORECASE,
)
_COMPONENT_COLOR = re.compile(
    rf"(?P<part>case|cover|sticker|airpods?|earbuds?|earphones?|headphones?|wallet|laptop|bag|hat|keys?|umbrella|phones?|tumbler)\b\s+(?:is|was|looks?|:)?\s*(?:{_COLOR_WORDS})\b",
    re.IGNORECASE,
)
_FLOOR = re.compile(
    r"지하\s*(?P<ko_basement>\d+)\s*층|\bB\s*(?P<basement>\d+)\s*(?:층|F|floor)?\b|(?P<floor>\d+)\s*(?:층|F\b|(?:st|nd|rd|th)?\s*floor\b)",
    re.IGNORECASE,
)
_ROOM = re.compile(r"\b(?:room|rm\.?)\s*#?\s*(\d{3,4})\b|(?<!\d)(\d{3,4})\s*호", re.IGNORECASE)


@dataclass(frozen=True)
class LocationEvidence:
    location_id: str | None
    text: str | None
    coordinate: tuple[float, float] | None


@dataclass(frozen=True)
class RuleSignals:
    text: float
    category: float
    time: float
    location: float
    distance_km: float | None
    time_gap_hours: float | None
    location_known: bool = False
    color_conflict: bool = False

    @property
    def score(self) -> float:
        return (
            TEXT_WEIGHT * self.text
            + CATEGORY_WEIGHT * self.category
            + TIME_WEIGHT * self.time
            + LOCATION_WEIGHT * self.location
        )

    @property
    def ranking_score(self) -> float:
        """Reweight only when neither coordinates nor location text supply evidence."""
        if self.distance_km is None and self.location == 0 and not self.location_known:
            return self.score / (1 - LOCATION_WEIGHT)
        return self.score


def _compact(text: str) -> str:
    normalized = unicodedata.normalize("NFKC", text).casefold()
    return "".join(character for character in normalized if character.isalnum())


def _bigrams(text: str) -> set[str]:
    return {text[index : index + 2] for index in range(len(text) - 1)} if len(text) > 1 else {text}


def _text_similarity(left: str, right: str) -> float:
    left_parts, right_parts = _bigrams(_compact(left)), _bigrams(_compact(right))
    if not left_parts or not right_parts:
        return 0.0
    return 2 * len(left_parts & right_parts) / (len(left_parts) + len(right_parts))


def _explicit_colors(post: Post) -> dict[str, set[str]]:
    colors: dict[str, set[str]] = {}
    text = " ".join((post.title, post.item_name or "", post.description))
    for pattern in (_COLOR_COMPONENT, _COMPONENT_COLOR):
        for match in pattern.finditer(text):
            part = match.group("part").casefold()
            key = (
                "케이스" if part in {"케이스", "case", "cover", "phone case", "airpod case", "airpods case"}
                else "스티커" if part in {"스티커", "sticker"}
                else "물건"
            )
            color = next(name for name in _COLORS if match.group(name) is not None)
            colors.setdefault(key, set()).add(color)
    return colors


def _color_conflict(source: Post, candidate: Post) -> bool:
    source_colors, candidate_colors = _explicit_colors(source), _explicit_colors(candidate)
    return any(
        part in candidate_colors and source_values.isdisjoint(candidate_colors[part])
        for part, source_values in source_colors.items()
    )


def _coordinates(post: Post) -> list[tuple[float, float]]:
    # The scalar columns mirror the first location for older clients. Use them only
    # when a post has no location rows (e.g. a legacy post or an in-memory test).
    locations = post.locations
    if locations:
        return [
            (float(location.latitude), float(location.longitude))
            for location in locations
            if location.latitude is not None and location.longitude is not None
        ]
    if post.latitude is not None and post.longitude is not None:
        return [(float(post.latitude), float(post.longitude))]
    return []


def _location_names(post: Post) -> list[str]:
    if post.locations:
        return [location.location_text for location in post.locations if location.location_text]
    return [post.location_text] if post.location_text else []


def _building_name(value: str) -> str:
    """Remove only a trailing floor from an already normalized location label."""
    return re.sub(
        r"(?:\s*(?:지하\s*\d+층|\d+층|B\s*\d+(?:층|F|floor)?|\d+F|\d+(?:st|nd|rd|th)?\s*floor))$",
        "", value, flags=re.IGNORECASE,
    ).strip()


def _location_text_score(source: Post, candidate: Post) -> float:
    best = 0.0
    for left in _location_names(source):
        for right in _location_names(candidate):
            if _compact(left) == _compact(right):
                return 1.0
            building = _compact(_building_name(left))
            if building and building == _compact(_building_name(right)):
                best = 0.7
    return best


def _location_rows(post: Post) -> list[LocationEvidence]:
    if post.locations:
        return [
            LocationEvidence(
                location.location_id,
                location.location_text,
                (float(location.latitude), float(location.longitude))
                if location.latitude is not None and location.longitude is not None else None,
            )
            for location in post.locations
        ]
    if post.location_text is not None or (post.latitude is not None and post.longitude is not None):
        return [LocationEvidence(
            None, post.location_text,
            (float(post.latitude), float(post.longitude))
            if post.latitude is not None and post.longitude is not None else None,
        )]
    return []


def _floor_number(text: str | None) -> int | None:
    if not text:
        return None
    floors = {
        -int(match.group("ko_basement") or match.group("basement"))
        if match.group("ko_basement") or match.group("basement")
        else int(match.group("floor"))
        for match in _FLOOR.finditer(text)
    }
    return next(iter(floors)) if len(floors) == 1 else None


def _detail_bonus(left: str | None, right: str | None) -> float:
    if not left or not right:
        return 0.0
    left_rooms = {match.group(1) or match.group(2) for match in _ROOM.finditer(left)}
    right_rooms = {match.group(1) or match.group(2) for match in _ROOM.finditer(right)}
    if left_rooms & right_rooms:
        return 0.05
    left_detail = _compact(_FLOOR.sub("", left))
    right_detail = _compact(_FLOOR.sub("", right))
    # A common word such as "sofa" is only a small tie-breaker within one ID.
    return 0.03 if len(left_detail) >= 2 and left_detail == right_detail else 0.0


def _v6_location_score(source: Post, candidate: Post) -> tuple[float, float | None]:
    """Preserve the previous coordinate-first behavior for ID-less posts and comparisons."""
    distance = _distance_km(source, candidate)
    return (exp(-distance / 3) if distance is not None else _location_text_score(source, candidate), distance)


def _location_score(source: Post, candidate: Post) -> tuple[float, float | None]:
    left_rows, right_rows = _location_rows(source), _location_rows(candidate)
    if not any(row.location_id for row in (*left_rows, *right_rows)):
        return _v6_location_score(source, candidate)

    best_score, best_distance = 0.0, None
    for left in left_rows:
        for right in right_rows:
            distance = (
                _haversine_km(left.coordinate, right.coordinate)
                if left.coordinate is not None and right.coordinate is not None else None
            )
            proximity = exp(-distance / 3) if distance is not None else None
            if left.location_id and right.location_id:
                if left.location_id == right.location_id:
                    score = 0.78 + (0.12 * exp(-distance / 0.5) if distance is not None else 0.0)
                    if (floor := _floor_number(left.text)) is not None and floor == _floor_number(right.text):
                        score += 0.07
                    score += _detail_bonus(left.text, right.text)
                else:
                    score = 0.65 * proximity if proximity is not None else 0.0
            elif proximity is not None:
                # One missing ID does not make an existing coordinate less reliable.
                score = proximity
            else:
                # A legacy post may still contain the building name in free text.
                left_name = location_display_text(left.location_id, left.text) if left.location_id else left.text
                right_name = location_display_text(right.location_id, right.text) if right.location_id else right.text
                score = 0.65 * _text_pair_score(left_name, right_name)
            score = min(1.0, score)
            if score > best_score or (
                score == best_score and distance is not None
                and (best_distance is None or distance < best_distance)
            ):
                best_score, best_distance = score, distance
    return best_score, best_distance


def _text_pair_score(left: str | None, right: str | None) -> float:
    if not left or not right:
        return 0.0
    if _compact(left) == _compact(right):
        return 1.0
    building = _compact(_building_name(left))
    return 0.7 if building and building == _compact(_building_name(right)) else 0.0


def _haversine_km(source: tuple[float, float], candidate: tuple[float, float]) -> float:
    source_lat, source_lon = radians(source[0]), radians(source[1])
    candidate_lat, candidate_lon = radians(candidate[0]), radians(candidate[1])
    latitude_difference = candidate_lat - source_lat
    longitude_difference = candidate_lon - source_lon
    arc = (
        sin(latitude_difference / 2) ** 2
        + cos(source_lat) * cos(candidate_lat) * sin(longitude_difference / 2) ** 2
    )
    return 6371.0088 * 2 * asin(min(1.0, sqrt(arc)))


def _distance_km(source: Post, candidate: Post) -> float | None:
    source_coordinates, candidate_coordinates = _coordinates(source), _coordinates(candidate)
    if not source_coordinates or not candidate_coordinates:
        return None
    return min(
        _haversine_km(source_point, candidate_point)
        for source_point in source_coordinates
        for candidate_point in candidate_coordinates
    )


def _time_gap_hours(source: Post, candidate: Post) -> float | None:
    if (
        source.event_start_at is None
        or source.event_end_at is None
        or candidate.event_start_at is None
        or candidate.event_end_at is None
    ):
        return None
    gap = max(source.event_start_at, candidate.event_start_at) - min(
        source.event_end_at, candidate.event_end_at
    )
    return max(0.0, gap.total_seconds() / 3600)


def rule_signals(source: Post, candidate: Post) -> RuleSignals:
    source_name = source.item_name or source.title
    candidate_name = candidate.item_name or candidate.title
    source_text = " ".join((source.title, source.item_name or "", source.description))
    candidate_text = " ".join((candidate.title, candidate.item_name or "", candidate.description))
    text_score = 0.7 * _text_similarity(source_name, candidate_name) + 0.3 * _text_similarity(
        source_text, candidate_text
    )

    category_score = float(source.category_id is not None and source.category_id == candidate.category_id)
    location_score, distance = _location_score(source, candidate)
    location_known = any(
        left.location_id and right.location_id
        for left in _location_rows(source) for right in _location_rows(candidate)
    )
    time_gap = _time_gap_hours(source, candidate)
    if time_gap is None:
        time_score = 0.0
    else:
        lost, found = (source, candidate) if source.post_type == "LOST" else (candidate, source)
        found_before_lost = found.event_end_at < lost.event_start_at
        decay = FOUND_BEFORE_LOST_DECAY_HOURS if found_before_lost else FOUND_AFTER_LOST_DECAY_HOURS
        time_score = exp(-time_gap / decay)

    return RuleSignals(
        text=text_score,
        category=category_score,
        time=time_score,
        location=location_score,
        distance_km=distance,
        time_gap_hours=time_gap,
        location_known=bool(location_known),
        color_conflict=_color_conflict(source, candidate),
    )


def score_posts(source: Post, candidate: Post) -> float:
    """Return a ranking score in [0, 1], not a match probability."""
    return rule_signals(source, candidate).ranking_score
