"""Bound concurrent outbound AI calls within one API process."""

from contextlib import contextmanager
from threading import BoundedSemaphore
from typing import Iterator, Literal

from app.core.config import get_settings


settings = get_settings()
_SLOTS = {
    "text": BoundedSemaphore(settings.ai_text_max_concurrency),
    "vision": BoundedSemaphore(settings.ai_vision_max_concurrency),
}


@contextmanager
def outbound_ai_slot(kind: Literal["text", "vision"]) -> Iterator[bool]:
    """Yield whether a bounded provider slot was acquired in time."""

    slot = _SLOTS[kind]
    acquired = slot.acquire(timeout=settings.ai_slot_wait_seconds)
    try:
        yield acquired
    finally:
        if acquired:
            slot.release()
