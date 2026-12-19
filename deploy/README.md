# Backend deployment

Server-side [compose.deploy.yaml](../compose.deploy.yaml) runs FastAPI, the image cleanup worker, and Caddy. PostgreSQL uses an external Supabase connection; the push worker runs under the optional `push` profile. Updating the Git remote and deploying the server are separate operations.

[Project documentation](../README.md)

## Services and request flow

```text
HTTPS request → Caddy :443 → backend :8000 → External PostgreSQL / Supabase Storage
                              ├─ storage-worker: Retry image deletion jobs
                              └─ push-worker: Optional FCM delivery
```

[Caddyfile](./Caddyfile) forwards requests for `APP_DOMAIN` to `backend:8000`. Backend and database ports are not exposed directly on the host. Airflow and the dashboard use separate Compose configurations.

## Prerequisites

- Docker, Compose, and the selected repository code on the server.
- DNS for the API domain and access to HTTP 80 and HTTPS 443.
- `backend/.env` with the actual `DATABASE_URL`, `JWT_SECRET_KEY`, email/Storage settings, and other enabled services.
- A repository-root `.env` with the actual domain, such as `APP_DOMAIN=api.example.com`.
- External Caddy volumes named `skku-caddy-data` and `skku-caddy-config`.

Use a `postgresql+psycopg://...` database URL and SSL settings appropriate to the connection environment. Unlike local Compose, deployment Compose does not override the database address. Prepare secrets only on the server, using the [environment example](../backend/.env.example).

## Initial startup

Run these commands from the **repository root on the deployment server**. Prepare the domain, environment files, and external database first. For an existing database, establish a recovery point before migrations.

```sh
docker volume create skku-caddy-data
docker volume create skku-caddy-config
docker compose -f compose.deploy.yaml build backend
docker compose -f compose.deploy.yaml run --rm --no-deps backend alembic upgrade head
docker compose -f compose.deploy.yaml up -d backend storage-worker caddy
docker compose -f compose.deploy.yaml ps
```

Check `https://<your-domain>/api/v1/health` and `/docs`. Health confirms the API process response; separately verify the database, photo, and authentication paths affected by the change.

## Code and configuration updates

Run after the selected code is available in the server working directory. Apply migrations first when the database changes. All workers must use the same image version as the API.

```sh
docker compose -f compose.deploy.yaml build backend
docker compose -f compose.deploy.yaml run --rm --no-deps backend alembic upgrade head
docker compose -f compose.deploy.yaml up -d --no-deps --force-recreate backend storage-worker
docker compose -f compose.deploy.yaml logs --tail 100 backend storage-worker
```

When push is enabled, configure `PUSH_ENABLED=true` and `.deps/firebase-admin.json`, then update the worker too.

```sh
docker compose -f compose.deploy.yaml --profile push up -d --force-recreate push-worker
```

Environment-file changes also require recreating the affected API and workers. Update Caddy when its domain or proxy configuration changes. Keep Caddy certificate volumes and database data across service recreation.

## Related documentation

- [Backend](../backend/README.md): APIs, configuration, and migrations.
- [Image storage policy](../docs/supabase-image-storage.md): Shared access rules, upload lifecycle, and asynchronous cleanup.
- [Push notifications](../backend/app/notifications/README.md): Outboxes, Firebase, and worker setup.
- [Frontend](../frontend/README.md): `EXPO_PUBLIC_API_URL` and mobile builds.
- [Airflow](../airflow/README.md): Independent analytics ingestion setup.
