# SKKU Finder

A lost-and-found platform for members of Sungkyunkwan University. Users sign up with a university email address, create posts with photos, find matching posts through search and recommendations, and confirm item returns in one-to-one chats. The interface supports Korean and English.

## Features

- **Accounts:** University email verification, sign-up and login, password reset, profiles, favorite posts, and account deletion.
- **Posts:** Lost and found posts, photo attachments, multiple campus locations, search filters, and completion status.
- **AI-assisted drafting:** Drafts from natural-language conversations and photos, reviewed by the user before publishing.
- **Matching recommendations:** Candidate post ranking based on item, category, time, and location signals, with optional Gemini embeddings.
- **Chat and notifications:** Post-linked one-to-one chats, photo messages, read tracking, return requests and confirmation, saved-condition alerts, and chat push notifications.
- **Analytics:** Usage events, recommendation runs, and return confirmations loaded into BigQuery and summarized with dbt and a dashboard.

## Architecture

```mermaid
flowchart LR
    Client[Expo / React Native] --> API[FastAPI]
    API --> DB[(PostgreSQL / pgvector)]
    API --> Storage[Supabase Storage]
    API --> AI[OpenAI / Ollama]
    API --> Embedding[Gemini embeddings - optional]
    DB --> Push[Push worker]
    Push --> FCM[Firebase Cloud Messaging]
    DB --> Cleanup[Image cleanup worker]
    Cleanup --> Storage
    DB --> Airflow[Airflow]
    Airflow --> Raw[BigQuery Raw]
    Raw --> Dbt[dbt]
    Dbt --> Mart[BigQuery Mart]
    Mart --> Dashboard[Streamlit]
```

FastAPI handles service requests. Separate workers handle image cleanup and push delivery. The analytics pipeline and dashboard have their own Compose configurations.

| Area | Technologies |
|---|---|
| Client | Expo SDK 57, React Native, TypeScript, Expo Router |
| API | Python 3.12, FastAPI, SQLAlchemy, Alembic |
| Data and images | PostgreSQL 17, pgvector, Supabase Storage |
| AI and recommendations | LangGraph, OpenAI, Ollama, Gemini embeddings |
| Notifications | React Native Firebase, Firebase Admin, FCM |
| Analytics | Airflow, BigQuery, dbt, Streamlit |
| Runtime and deployment | Docker Compose, Caddy |

## Directory structure and documentation

```text
skku-lost-and-found/
├── backend/              # API, data models, workers, tests, and evaluation
├── frontend/             # Mobile and web client
├── airflow/              # PostgreSQL-to-BigQuery loading and dbt execution
├── dbt/                  # Analytics models and data tests
├── dashboard/            # Analytics dashboard
├── deploy/               # HTTPS proxy configuration and deployment guide
├── docs/                 # Shared data contracts, operating policies, and metrics
├── compose.yaml          # Local database, API, and workers
└── compose.deploy.yaml   # Server configuration with an external database
```

Each area's README links to its feature documentation.

- [Backend](./backend/README.md): Authentication, accounts, posts, recommendations, chat, notifications, and AI APIs.
- [Frontend](./frontend/README.md): Screen structure, API integration, and mobile/web development.
- [Airflow](./airflow/README.md): Raw synchronization, the DAG, and runtime configuration.
- [dbt](./dbt/README.md): Analytics models, metrics, and data tests.
- [Dashboard](./dashboard/README.md): Analytics screens and query requirements.
- [Deployment](./deploy/README.md): Server Compose, Caddy, and workers.
- [Shared documentation](./docs/README.md): Data contracts, operating policies, and metric definitions across modules.

## Requirements

- Docker and Docker Compose v2 for the backend and local database.
- Node.js and npm for the frontend. React Native 0.86 requires Node `^20.19.4`, `^22.13.0`, `^24.3.0`, or `>=25.0.0`.
- A Supabase project and private Storage bucket for photo uploads.
- An SMTP account for real email delivery. Local development can use console delivery.
- A development build with Firebase configuration and an Android/iOS environment for the full mobile feature set.

Configure AI, embeddings, push notifications, and BigQuery for the features you use. Running the backend in Docker does not require Python on the host.

## Local setup

The commands below use PowerShell from the repository root.

### 1. Environment variables

```powershell
Copy-Item backend/.env.example backend/.env
Copy-Item frontend/.env.example frontend/.env.local
```

Update the example values in `backend/.env` for your environment. The comments in the [environment example](./backend/.env.example) describe each variable and where to obtain or configure its value.

- Replace the `AI_PROVIDER` placeholder with `ollama` or `openai`.
- For local development without real email delivery, set `EMAIL_DELIVERY_MODE=console`. Verification codes appear in the backend logs.
- Set `LANGSMITH_TRACING=false` when tracing is not needed.
- Set `SUPABASE_URL`, `SUPABASE_STORAGE_KEY`, and `SUPABASE_STORAGE_BUCKET` to use photos.

Local Compose overrides `DATABASE_URL` and `JWT_SECRET_KEY` with development values. Its API and workers connect to the local `db` service even if `backend/.env` contains a different database URL.

### 2. Database and backend

```powershell
docker compose up -d --wait db
docker compose build backend storage-worker
docker compose run --rm backend alembic upgrade head
docker compose up -d backend storage-worker
docker compose ps
```

- Health: [GET /api/v1/health](http://127.0.0.1:8000/api/v1/health)
- API explorer: [Swagger UI](http://127.0.0.1:8000/docs)
- OpenAPI: [API schema](http://127.0.0.1:8000/api/v1/openapi.json)

### 3. Frontend

```powershell
cd frontend
npm ci
npm run web
```

The web client uses `EXPO_PUBLIC_API_URL=http://localhost:8000/api/v1` in `frontend/.env.local`. Mobile development and map/push configuration are covered in the [frontend README](./frontend/README.md). Default Compose exposes the API only on `127.0.0.1`; physical devices need a deployed API or a separately configured LAN address.

Analytics has separate setup instructions for [Airflow](./airflow/README.md), [dbt](./dbt/README.md), and the [dashboard](./dashboard/README.md).

## Validation

Run backend tests from the repository root. Unit and API tests use their own database overrides; PostgreSQL integration tests require a separate test database.

```powershell
docker compose run --rm -e GEMINI_API_KEY= backend python -m pytest -q
```

Run frontend checks from `frontend/`.

```powershell
npm run lint
npx tsc --noEmit
node --test tests/*.test.mjs
```
