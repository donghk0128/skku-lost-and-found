# Push notifications

This module records delivery jobs for new posts matching saved search conditions and for new chat messages. A separate worker sends them through Firebase Cloud Messaging. Outbox entries are created within API transactions, and only committed work is delivered.

[Backend documentation](../../README.md)

## Device API

The base path is `/api/v1/users/me/push-devices`. A Bearer access token is required.

| Method | Path | Input | Result |
|---|---|---|---|
| `POST` | Base path | `installation_id`, `platform`, `fid`, `refresh_token` | Link a device to the current login session, `204` |
| `DELETE` | `/{installation_id}` | Installation ID in the path | Unregister the current account's device, `204` |

`installation_id` is a UUID; `platform` is `android` or `ios`. `fid` is a Firebase Installation ID. Registration requires a valid refresh token for the same account as the access token. Expo Push Tokens are not used.

Per-condition switches are managed through the [saved search condition API](../users/README.md#saved-search-condition-api). Device-wide preferences and OS permissions are managed by the [frontend](../../../frontend/README.md).

## Notification rules

- **Saved-condition alerts:** Shared search filters are applied to new posts created by other users after the condition was enabled. Editing posts, saving/re-enabling conditions, or registering devices does not backfill existing posts. Multiple matching conditions are deduplicated per account/post and device.
- **Chat alerts:** Newly committed messages are sent to the other participant's registered devices. Retrying the same `client_message_id` does not create another notification.
- Before delivery, the worker rechecks session, device ownership, post, and condition state. For chat, it cancels outdated work based on read state, closed rooms, and newer messages in the same room.

The worker alternates between the two outboxes. Transient failures retry exponentially starting at 60 seconds by default, with at most 6 attempts and a 24-hour pending lifetime. These limits are configurable. An ambiguous network result can cause another attempt; FCM acceptance does not prove receipt by the device.

## Server setup and execution

From the repository root:

1. Set `PUSH_ENABLED=true` and, when needed, `FIREBASE_PROJECT_ID` in `backend/.env`.
2. Place the server service-account file at `.deps/firebase-admin.json`. It is mounted read-only into the worker, not the API.
3. Apply migrations, recreate the API, and start the worker.

```powershell
docker compose run --rm backend alembic upgrade head
docker compose up -d --force-recreate backend
docker compose --profile push up -d --build push-worker
docker compose logs -f push-worker
```

Deployment Compose has the same `push` profile. `PUSH_ENABLED=false` is the default, and the push worker is not started by the default command. A local Python worker uses `FIREBASE_CREDENTIALS_PATH` or ADC; the Compose worker uses the mounted file described above.

## Mobile integration

The client registers and receives messages through React Native Firebase. Android uses data messages and local notifications to update each room's notification, while iOS uses APNs. Firebase client configuration files and the server Admin credential serve different purposes. Configuration files, development builds, and physical-device API addresses are covered in the [frontend README](../../../frontend/README.md#maps-and-push-configuration).

## Key files

- [router.py](./router.py): Installation/FID registration and session validation.
- [model.py](./model.py): Devices, saved-condition/chat notifications, and per-device delivery state.
- [service.py](./service.py): Recipient selection, deduplication, cancellation, and retries.
- [sender.py](./sender.py): Firebase Admin transport.
- [worker.py](./worker.py): Separate delivery process.
