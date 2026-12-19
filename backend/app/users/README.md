# Accounts and saved search conditions

This module manages the signed-in user's profile, password, own posts, favorite posts, saved search conditions, and account deletion. All APIs require a Bearer access token.

[Backend documentation](../../README.md)

## Account API

The base path is `/api/v1/users/me`.

| Method | Path | Purpose |
|---|---|---|
| `GET` | Base path | Get the current user |
| `PATCH` | Base path | Change `nickname` |
| `POST` | `/password` | Verify the current password and set a new password |
| `GET` | `/posts` | List the user's posts |
| `GET` | `/favorites` | List favorite posts |
| `GET` | `/favorites/{post_id}` | Get favorite state as `saved` |
| `POST` | `/favorites/{post_id}` | Add a favorite, `204` |
| `DELETE` | `/favorites/{post_id}` | Remove a favorite, `204` |

Nicknames must be unique and contain 2–30 characters after NFKC normalization and trimming. Lists accept `limit` and `offset` and return `items`, `total`, `limit`, and `offset`. Password changes require `current_password`, `password`, and `password_confirmation`.

## Saved search condition API

The base path is `/api/v1/users/me/keyword-conditions`.

| Method | Path | Purpose |
|---|---|---|
| `POST` | Base path | Save `post_type` and `conditions`, `201` |
| `GET` | Base path | List the user's saved conditions |
| `PATCH` | `/{condition_id}` | Change `notification_enabled` |
| `DELETE` | `/{condition_id}` | Delete a saved condition, `204` |

`conditions` uses the [post search filter](../posts/README.md#search-and-lists) format and must contain at least one condition. Notifications are off by default. Only posts created after enabling the condition are eligible; existing posts are not backfilled. Actual push delivery also requires [device registration and notification configuration](../notifications/README.md).

## Account deletion API

Call these endpoints under `/api/v1/users/me` in order:

1. `POST /withdrawal/password`: Verify `current_password` and receive `withdrawal_token` and `expires_at`.
2. `POST /withdrawal/send-code`: Request an email code using `withdrawal_token`.
3. `POST /withdrawal/verify-email`: Verify the email with `withdrawal_token` and `code`.
4. `DELETE /api/v1/users/me`: Delete the account with `withdrawal_token` and `confirmed: true`, returning `204`.

Account deletion removes the account, its posts, and related data, and queues photo deletion jobs. Chat history remains available when the other participant is still present, with the deleted participant's information removed. The image cleanup worker retries file deletion.

## Key files

- [router.py](./router.py), [schemas.py](./schemas.py): Account APIs and request/response contracts.
- [service.py](./service.py), [repository.py](./repository.py): Profile, password, and favorite post operations.
- [keyword_conditions.py](./keyword_conditions.py): Saved search conditions and per-condition notification switches.
- [withdrawal.py](./withdrawal.py): Account deletion verification and related data cleanup.
- [model.py](./model.py): Account, session, favorite, and saved-condition models.
