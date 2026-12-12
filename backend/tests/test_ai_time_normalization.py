import os
from datetime import datetime
from zoneinfo import ZoneInfo

os.environ["DATABASE_URL"] = "sqlite+pysqlite:///:memory:"

from app.ai.core.schemas import RequiredFields
from app.ai.service import AIDraftService


def test_required_fields_recovers_inconsistent_time_precision():
    last_week = RequiredFields.model_validate({
        "event_start_date": "2026-11-30",
        "event_end_date": "2026-12-06",
        "event_start_time": None,
        "event_end_time": None,
        "time_precision": "RANGE",
        "missing_fields": [],
    })
    assert last_week.time_precision == "DATE_ONLY"

    no_date = RequiredFields.model_validate({
        "event_start_date": None,
        "event_end_date": None,
        "event_start_time": None,
        "event_end_time": None,
        "time_precision": "RANGE",
        "missing_fields": [],
    })
    assert no_date.time_precision is None
    assert no_date.missing_fields == ["event_time"]

    approximate = RequiredFields.model_validate({
        "event_start_date": "2026-12-03",
        "event_end_date": "2026-12-03",
        "event_start_time": "15:00:00",
        "event_end_time": "15:00:00",
        "time_precision": "APPROXIMATE",
        "missing_fields": [],
    })
    assert approximate.time_precision == "APPROXIMATE"


def test_ai_event_range_never_ends_after_the_draft_time():
    reference_time = datetime(2026, 12, 13, 17, 30, tzinfo=ZoneInfo("Asia/Seoul"))

    today = RequiredFields.model_validate({
        "event_start_date": "2026-12-13",
        "event_end_date": "2026-12-13",
        "event_start_time": None,
        "event_end_time": None,
        "time_precision": "DATE_ONLY",
        "missing_fields": [],
    })
    start_at, end_at = AIDraftService._event_range(today, reference_time)
    assert start_at == datetime(2026, 12, 13, tzinfo=ZoneInfo("Asia/Seoul"))
    assert end_at == reference_time

    tomorrow = today.model_copy(update={
        "event_start_date": reference_time.date().replace(day=14),
        "event_end_date": reference_time.date().replace(day=14),
    })
    assert AIDraftService._event_range(tomorrow, reference_time) == (None, None)
