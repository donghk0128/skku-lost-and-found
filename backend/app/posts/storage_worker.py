"""Run durable Storage cleanup without delaying user requests."""

import logging
import signal
from threading import Event

from app.core.database import SessionLocal
from app.posts.storage_jobs import cleanup_next
from app.users.model import User  # noqa: F401 - register Post.author relationship

logger = logging.getLogger(__name__)


def main() -> None:
    stopping = Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda *_: stopping.set())
    while not stopping.is_set():
        try:
            with SessionLocal() as db:
                worked = cleanup_next(db)
        except Exception:
            logger.exception("Storage cleanup worker failed; retrying")
            worked = False
        if not worked:
            stopping.wait(10)


if __name__ == "__main__":
    main()
