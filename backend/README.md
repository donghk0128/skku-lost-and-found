# Backend

The backend provides the FastAPI server, image cleanup worker, and push worker. PostgreSQL stores authentication and account data, posts, photo metadata, recommendations, chats, return confirmations, and usage events. Photo files are stored in Supabase Storage.

[Project overview and local setup](../README.md)

## Structure and responsibilities

```text
backend/
├── app/
│   ├── main.py          # Application setup, router registration, and error responses
│   ├── core/            # Configuration, database sessions, and shared authentication
│   ├── auth/            # University email verification and login sessions
│   ├── users/           # Profiles, favorites, saved search conditions, and account deletion
│   ├── posts/           # Posts, photos, locations, and the image cleanup worker
│   ├── matching/        # Candidate scores, embeddings, and recommendation runs
│   ├── chat/            # One-to-one conversations and return confirmation
│   ├── notifications/   # Device registration, notification outboxes, and delivery worker
│   ├── events/          # Usage event collection
│   ├── email/           # SMTP and console email delivery
│   └── ai/              # Post draft APIs and workflow
├── alembic/             # Database schema and data migrations
├── tests/               # Unit, API, and database integration tests
├── scripts/             # Evaluation, data preparation, and migration tools
└── evaluation/          # Fixed evaluation inputs and experiment results
```

Each `router.py` handles authentication and request validation before calling its service layer. Feature-level `schemas.py` files define input/output contracts, and `model.py` files define database models. Features with a separate query layer use `repository.py`.

## Feature documentation and APIs

The base path is `/api/v1`. Feature endpoints extend the paths below.

| Area | Path | Documentation |
|---|---|---|
| Authentication | `/auth` | [Email verification, sign-up, login, and password reset](./app/auth/README.md) |
| Accounts | `/users/me` | [Profiles, own posts, favorites, saved conditions, and account deletion](./app/users/README.md) |
| Posts | `/posts`, `/categories` | [Post, location, and photo APIs](./app/posts/README.md) |
| Recommendations | `/posts/{post_id}/recommendations`, `/posts/{post_id}/ranked-candidates` | [Matching and embeddings](./app/matching/README.md) |
| Chat | `/chat/rooms` | [Messages, photos, read tracking, return confirmation, and WebSocket](./app/chat/README.md) |
| Push | `/users/me/push-devices` | [Device registration and the notification worker](./app/notifications/README.md) |
| Events | `/events` | [Usage event collection](./app/events/README.md) |
| AI drafts | `/ai` | [AI post drafts](./app/ai/README.md) |

- [Recommendation evaluation](./evaluation/README.md): Fixed datasets and evaluation commands.
- [Shared documentation](../docs/README.md): Data contracts, operating policies, and metric definitions across modules.

## Common API contracts

- Protected APIs require `Authorization: Bearer <access_token>`. Token issuance and refresh are described in the authentication guide.
- Standard lists return `items`, `total`, `limit`, and `offset`. Chat messages use a `sequence` cursor.
- Application errors use `{"error":{"code":"...","message":"..."}}`. Request validation errors return `422` with additional `details`.
- `GET /api/v1/health` returns `{"status":"ok"}`. It checks the API process response, not database or external service connectivity.
- The running server exposes full request/response schemas through [Swagger UI](http://127.0.0.1:8000/docs) and [OpenAPI](http://127.0.0.1:8000/api/v1/openapi.json).

## Configuration and execution

Configuration is defined by the [environment example](./.env.example), [settings class](./app/core/config.py), and [Dockerfile](./Dockerfile). The container installs `requirements.lock`; `requirements.txt` defines dependency ranges.

| Setting | Purpose |
|---|---|
| `DATABASE_URL`, `JWT_SECRET_KEY` | Database connection and token signing; overridden by local Compose |
| `EMAIL_DELIVERY_MODE`, `SMTP_*` | Local `console` delivery or real SMTP verification email |
| `ALLOWED_EMAIL_DOMAIN` | Allowed domains; default `skku.edu,g.skku.edu` |
| `SUPABASE_URL`, `SUPABASE_STORAGE_KEY`, `SUPABASE_STORAGE_BUCKET` | Post and chat photo storage |
| `CORS_ALLOWED_ORIGINS` | JSON array of web client origins |
| `GEMINI_API_KEY` | Optional post embedding generation |
| `PUSH_ENABLED`, `FIREBASE_*` | Notification enqueueing and worker delivery |

Replace the example `AI_PROVIDER` value with `ollama` or `openai`. [AI configuration and request limits](./app/ai/README.md#configuration-and-request-limits) covers model settings and quotas.

Follow the [root setup guide](../README.md#local-setup) for initial installation. Run subsequent migrations, log commands, and tests from the repository root.

```powershell
docker compose run --rm backend alembic upgrade head
docker compose logs -f backend storage-worker
docker compose run --rm -e GEMINI_API_KEY= backend python -m pytest -q
```

`storage-worker` processes image cleanup jobs. `push-worker` sends enabled push notifications. Server runtime configuration is covered in the [deployment README](../deploy/README.md).
