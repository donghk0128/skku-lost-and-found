"""Discard local-volume image references before enabling Supabase Storage.

Run without --apply to inspect counts. This never removes the Docker volume.
"""

import argparse

from sqlalchemy import create_engine, text

from app.core.config import get_settings


def discard(engine, *, apply: bool, expected_post_images: int | None = None,
            expected_chat_images: int | None = None) -> dict[str, int]:
    with engine.begin() as connection:
        counts = {
            "post_images": connection.scalar(text("SELECT count(*) FROM post_images")),
            "chat_images": connection.scalar(text("SELECT count(*) FROM chat_message_images")),
            "image_messages_with_text": connection.scalar(text(
                "SELECT count(*) FROM chat_messages WHERE message_type = 'IMAGE' "
                "AND content IS NOT NULL AND length(trim(content)) > 0"
            )),
            "image_messages_without_text": connection.scalar(text(
                "SELECT count(*) FROM chat_messages WHERE message_type = 'IMAGE' "
                "AND (content IS NULL OR length(trim(content)) = 0)"
            )),
        }
        if apply:
            if expected_post_images is None or expected_chat_images is None:
                raise ValueError("Expected post and chat image counts are required for --apply")
            if counts["post_images"] != expected_post_images or counts["chat_images"] != expected_chat_images:
                raise ValueError("Image counts changed since the dry run; inspect again before applying")
            # Message deletion cascades to its images and queued push notifications.
            connection.execute(text(
                "DELETE FROM chat_messages WHERE message_type = 'IMAGE' "
                "AND (content IS NULL OR length(trim(content)) = 0)"
            ))
            connection.execute(text("DELETE FROM chat_message_images"))
            connection.execute(text(
                "UPDATE chat_messages SET message_type = 'TEXT', upload_fingerprint = NULL "
                "WHERE message_type = 'IMAGE'"
            ))
            connection.execute(text("DELETE FROM post_images"))
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Permanently remove legacy image references")
    parser.add_argument("--expected-post-images", type=int)
    parser.add_argument("--expected-chat-images", type=int)
    args = parser.parse_args()
    engine = create_engine(get_settings().database_url)
    try:
        print(discard(engine, apply=args.apply, expected_post_images=args.expected_post_images,
                      expected_chat_images=args.expected_chat_images))
        print("Legacy image references discarded." if args.apply else "Dry run only; pass --apply to discard.")
    finally:
        engine.dispose()
