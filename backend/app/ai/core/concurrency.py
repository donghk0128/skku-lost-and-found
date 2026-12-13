"""Bound concurrent outbound AI calls within one API process."""

from contextlib import contextmanager
from threading import BoundedSemaphore, Lock
from typing import Hashable, Iterator, Literal

from app.core.config import get_settings


settings = get_settings()
_SLOTS = {
    "text": BoundedSemaphore(settings.ai_text_max_concurrency),
    "vision": BoundedSemaphore(settings.ai_vision_max_concurrency),
}
_ACTIVE_USER_REQUESTS: set[Hashable] = set()
_ACTIVE_USER_REQUESTS_LOCK = Lock()
_VISION_WAITERS = 0
_VISION_WAITERS_LOCK = Lock()


def _acquire_slot(kind: Literal["text", "vision"]) -> bool:
    """Acquire immediately or join the bounded vision waiting queue."""

    global _VISION_WAITERS
    slot = _SLOTS[kind]
    if slot.acquire(blocking=False):
        return True
    if kind == "vision":
        with _VISION_WAITERS_LOCK:
            if _VISION_WAITERS >= settings.ai_vision_max_waiters:
                return False
            _VISION_WAITERS += 1
        try:
            return slot.acquire(timeout=settings.ai_slot_wait_seconds)
        finally:
            with _VISION_WAITERS_LOCK:
                _VISION_WAITERS -= 1
    return slot.acquire(timeout=settings.ai_slot_wait_seconds)


@contextmanager
def outbound_ai_slot(kind: Literal["text", "vision"]) -> Iterator[bool]:
    """Yield whether a bounded provider slot was acquired in time."""

    slot = _SLOTS[kind]
    acquired = _acquire_slot(kind)
    try:
        yield acquired
    finally:
        if acquired:
            slot.release()


@contextmanager
def user_ai_request(user_id: Hashable) -> Iterator[bool]:
    """Allow at most one active AI workflow per user in this API process."""

    # ponytail: process-local for the current one-worker deployment; use a shared
    # lease when the API is scaled to multiple workers or instances.
    with _ACTIVE_USER_REQUESTS_LOCK:
        acquired = user_id not in _ACTIVE_USER_REQUESTS
        if acquired:
            _ACTIVE_USER_REQUESTS.add(user_id)
    try:
        yield acquired
    finally:
        if acquired:
            with _ACTIVE_USER_REQUESTS_LOCK:
                _ACTIVE_USER_REQUESTS.remove(user_id)
