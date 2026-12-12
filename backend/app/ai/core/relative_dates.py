"""Deterministic KST ranges for conventional relative-date expressions."""

from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
import re
from zoneinfo import ZoneInfo

from .schemas import TimePrecision


WEEK_START = 0  # Monday; shared by Korean and English expressions.
KST = ZoneInfo("Asia/Seoul")


@dataclass(frozen=True)
class RelativeDateRange:
    start_date: date
    end_date: date
    start_time: time | None
    end_time: time | None
    precision: TimePrecision


def _date_only(day: date) -> RelativeDateRange:
    return RelativeDateRange(day, day, None, None, "DATE_ONLY")


def _range(start: date, end: date, end_time: time = time(23, 59, 59)) -> RelativeDateRange:
    return RelativeDateRange(start, end, time.min, end_time, "RANGE")


def resolve_relative_date(text: str, reference_time: datetime) -> RelativeDateRange | None:
    """Resolve the last conventional relative-date expression in user text."""

    reference = reference_time.astimezone(KST)
    today = reference.date()
    monday = today - timedelta(days=(today.weekday() - WEEK_START) % 7)
    previous_month_end = today.replace(day=1) - timedelta(days=1)
    candidates: list[tuple[int, RelativeDateRange]] = []

    def add(pattern: str, value: RelativeDateRange) -> None:
        candidates.extend(
            (match.start(), value) for match in re.finditer(pattern, text, re.IGNORECASE)
        )

    add(r"(?<!\w)(?:지난\s*주|last\s+week)(?!\s*end|말|\w)", _range(monday - timedelta(days=7), monday - timedelta(days=1)))
    add(r"(?<!\w)(?:이번\s*주|this\s+week)(?!\s*end|말|\w)", _range(monday, today, reference.time().replace(tzinfo=None, microsecond=0)))
    add(r"(?<!\w)(?:지난\s*달|last\s+month)(?!\w)", _range(previous_month_end.replace(day=1), previous_month_end))
    add(r"(?<!\w)(?:그저께|the\s+day\s+before\s+yesterday)(?!\w)", _date_only(today - timedelta(days=2)))
    add(r"(?<!\w)(?<!before\s)(?:어제|yesterday)(?!\w)", _date_only(today - timedelta(days=1)))
    add(r"(?<!\w)(?:오늘|today)(?!\w)", _date_only(today))

    friday_delta = (today.weekday() - 4) % 7 or 7
    add(r"(?<!\w)(?:지난\s*금요일|last\s+friday)(?!\w)", _date_only(today - timedelta(days=friday_delta)))

    for match in re.finditer(r"(?<!\w)(\d+)\s*(?:일\s*전|days?\s+ago)(?!\w)", text, re.IGNORECASE):
        candidates.append((match.start(), _date_only(today - timedelta(days=int(match.group(1))))))
    add(r"(?<!\w)a\s+week\s+ago(?!\w)", _date_only(today - timedelta(days=7)))

    add(r"(?<!\w)(?:이번\s*주말|this\s+weekend)(?!\w)", _range(monday + timedelta(days=5), monday + timedelta(days=6)))
    add(r"(?<!\w)(?:지난\s*주말|last\s+weekend)(?!\w)", _range(monday - timedelta(days=2), monday - timedelta(days=1)))
    add(r"(?<!\w)엊그제(?!\w)", _range(today - timedelta(days=2), today - timedelta(days=1)))

    return max(candidates, key=lambda candidate: candidate[0])[1] if candidates else None
