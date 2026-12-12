from datetime import date, datetime, time, timezone
from zoneinfo import ZoneInfo

import pytest

from app.ai.core.relative_dates import RelativeDateRange, resolve_relative_date


KST = ZoneInfo("Asia/Seoul")


@pytest.mark.parametrize(
    ("reference", "text", "expected"),
    [
        (datetime(2026, 12, 13, 17, 30, tzinfo=KST), "지난주", RelativeDateRange(date(2026, 11, 30), date(2026, 12, 6), time.min, time(23, 59, 59), "RANGE")),
        (datetime(2026, 12, 14, 9, 0, tzinfo=KST), "last week", RelativeDateRange(date(2026, 12, 7), date(2026, 12, 13), time.min, time(23, 59, 59), "RANGE")),
        (datetime(2026, 12, 31, 20, 0, tzinfo=KST), "지난달", RelativeDateRange(date(2026, 11, 1), date(2026, 11, 30), time.min, time(23, 59, 59), "RANGE")),
        (datetime(2027, 1, 1, 8, 0, tzinfo=KST), "last month", RelativeDateRange(date(2026, 12, 1), date(2026, 12, 31), time.min, time(23, 59, 59), "RANGE")),
        (datetime(2026, 12, 13, 15, 5, tzinfo=timezone.utc), "어제", RelativeDateRange(date(2026, 12, 13), date(2026, 12, 13), None, None, "DATE_ONLY")),
        (datetime(2026, 12, 13, 17, 30, tzinfo=KST), "the day before yesterday", RelativeDateRange(date(2026, 12, 11), date(2026, 12, 11), None, None, "DATE_ONLY")),
        (datetime(2026, 12, 13, 17, 30, tzinfo=KST), "엊그제", RelativeDateRange(date(2026, 12, 11), date(2026, 12, 12), time.min, time(23, 59, 59), "RANGE")),
        (datetime(2026, 12, 13, 17, 30, tzinfo=KST), "a week ago", RelativeDateRange(date(2026, 12, 6), date(2026, 12, 6), None, None, "DATE_ONLY")),
        (datetime(2026, 12, 13, 17, 30, tzinfo=KST), "이번 주", RelativeDateRange(date(2026, 12, 7), date(2026, 12, 13), time.min, time(17, 30), "RANGE")),
        (datetime(2026, 12, 13, 17, 30, tzinfo=KST), "last weekend", RelativeDateRange(date(2026, 12, 5), date(2026, 12, 6), time.min, time(23, 59, 59), "RANGE")),
        (datetime(2026, 12, 13, 17, 30, tzinfo=KST), "3 days ago", RelativeDateRange(date(2026, 12, 10), date(2026, 12, 10), None, None, "DATE_ONLY")),
        (datetime(2026, 12, 13, 17, 30, tzinfo=KST), "지난 금요일", RelativeDateRange(date(2026, 12, 11), date(2026, 12, 11), None, None, "DATE_ONLY")),
    ],
)
def test_relative_date_table(reference, text, expected):
    assert resolve_relative_date(text, reference) == expected


@pytest.mark.parametrize("text", ["얼마 전에", "recently"])
def test_vague_relative_dates_remain_unresolved(text):
    assert resolve_relative_date(text, datetime(2026, 12, 13, tzinfo=KST)) is None


def test_original_last_week_sentence():
    resolved = resolve_relative_date(
        "i lost my wallet last week at the chemistry hall 3rd floor",
        datetime(2026, 12, 13, 17, 30, tzinfo=KST),
    )
    assert resolved == RelativeDateRange(
        date(2026, 11, 30), date(2026, 12, 6), time.min, time(23, 59, 59), "RANGE"
    )
