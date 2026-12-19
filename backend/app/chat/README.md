# Chat and return confirmation

This module provides one-to-one conversations between post authors and requesters, photo messages, read tracking, and return confirmation. All HTTP APIs and photo endpoints are restricted to chat participants.

[Backend documentation](../../README.md)

## HTTP API

The base path is `/api/v1/chat/rooms`. A Bearer access token is required.

| Method | Path | Purpose |
|---|---|---|
| `POST` | Base path | Start a chat for `post_id` or return the existing room |
| `GET` | Base path | List the user's non-hidden chats with `limit` and `offset` |
| `GET` | `/{room_id}` | Room, other participant, read state, and return state |
| `POST` | `/{room_id}/close` | Leave with `{"reason":"GENERAL"}` |
| `GET` | `/{room_id}/messages` | Messages after `after`; `limit` defaults to 50, maximum 100 |
| `POST` | `/{room_id}/messages` | Send text, `201` |
| `POST` | `/{room_id}/images` | Send photos with an optional caption, `201` |
| `PATCH` | `/{room_id}/read` | Mark messages through `sequence` as read |
| `GET` | `/{room_id}/messages/{message_id}/images/{image_id}` | Participant-only photo |
| `GET` | `/{room_id}/messages/{message_id}/image` | Legacy endpoint for the first photo |
| `GET` | `/{room_id}/pair-candidates` | Eligible opposite-type posts owned by the requester |
| `POST` | `/{room_id}/return-pair` | Request return confirmation |
| `POST` | `/{room_id}/return-pair/confirm` | Confirm the other participant's request |
| `POST` | `/{room_id}/return-pair/reject` | Cancel or reject a request |

A user cannot start a new chat on their own post or a deleted/completed post. Rooms are reused for the same post and requester. Room responses include the last message, unread count, other participant's nickname, and post/return status.

## Messages and photos

Text requests accept `content` (1–2,000 characters) and an optional `client_message_id` (up to 64 characters). Retrying the same identifier prevents duplicate storage; the identifier cannot be reused for different content.

Photo requests use either the multipart `files` list or the legacy single `file`. They may also include `content` and `client_message_id`. JPEG, PNG, and WebP are supported, with a 5MiB limit per photo and up to 10 photos/50MiB per message. Photos are stored in private Supabase Storage and served through authenticated APIs.

Messages have an increasing room-local `sequence`. List responses contain `items`, `next_after`, and `has_more`; pass `next_after` as the next request's `after`. Message types are `TEXT`, `IMAGE`, and `SYSTEM`. System messages represent leaving, return requests, confirmations, and other state changes, and may include post links.

## WebSocket

Connect to `WS /api/v1/chat/rooms/{room_id}/ws?after=0`. Send authentication in the first frame within 10 seconds of connecting.

```json
{"token":"<access_token>"}
```

Subsequent text-message frames use this format:

```json
{"content":"Can we meet at the Student Center for the handover?","client_message_id":"message-001"}
```

The server sends `message`, `return_pair`, `post_status`, `room_closed`, and `error` events. On reconnect, set `after` to the last received sequence to resume message delivery. Photo uploads and read updates use HTTP APIs.

## Returns and conversation lifecycle

`counterpart_post_id` is optional in a return request. Linking two posts requires an open, opposite-type post owned by the requester. A request must be confirmed by the other participant; the requester cannot confirm their own request. Confirmation completes both posts when two are linked, or only the original post when no additional post is linked.

Existing conversations remain available after return confirmation or post completion. Leaving closes the room and hides it from that user's list. Rooms left by all participants are cleaned up along with their messages and photos. If a participant deletes their account, history remains available to the remaining participant.

## Structure and validation

[router.py](./router.py) handles HTTP and WebSocket connections; [service.py](./service.py) implements participant access, messaging, and return rules. [model.py](./model.py) and [schemas.py](./schemas.py) define database/API structures for rooms, members, messages, photos, and return pairs. [Push notifications](../notifications/README.md) covers delivery outboxes and mobile setup.

Run related API tests from the repository root.

```powershell
docker compose run --rm backend python -m pytest -q tests/test_chat_api.py tests/test_chat_groups.py tests/test_chat_system_migration.py
```

Concurrency tests in `test_chat_postgres.py` require a migrated, disposable test database configured with `TEST_CHAT_DATABASE_URL`.
