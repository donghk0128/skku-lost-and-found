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
├── backend/              # API, AI, data models, workers, tests, and evaluation
├── frontend/             # Mobile and web client
├── airflow/              # PostgreSQL-to-BigQuery loading and dbt execution
├── dbt/                  # Analytics models and data tests
├── dashboard/            # Analytics dashboard
├── deploy/               # HTTPS proxy configuration and deployment guide
├── docs/                 # Shared data contracts, operating policies, and metrics
├── compose.yaml          # Local database, API, and workers
└── compose.deploy.yaml   # Server configuration with an external database
```

The tree above is a high-level map of the repository. For detailed directory structures and file-level responsibilities, follow the README for each area below.

- [Backend](./backend/README.md): Authentication, accounts, posts, recommendations, chat, notifications, and AI APIs.
- [Frontend](./frontend/README.md): Screen structure, API integration, and mobile/web development.
- [AI](./backend/app/ai/README.md): AI architecture, providers, workflows, and development guidance.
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

#### External services and credentials

Only configure services used by your environment. Keep real keys and credential files out of Git; commit only the provided example files and placeholder values.

| Service | Environment variables or files | Purpose | Where to obtain or configure |
|---|---|---|---|
| Supabase | `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_STORAGE_KEY`, `SUPABASE_STORAGE_BUCKET` | PostgreSQL and private image storage | [Database connection](https://supabase.com/docs/guides/database/connecting-to-postgres), [API keys](https://supabase.com/docs/guides/getting-started/api-keys), and [Storage buckets](https://supabase.com/docs/guides/storage/buckets/creating-buckets) |
| OpenAI | `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `AI_MODEL`, `AI_VISION_MODEL` | AI-assisted text drafting and photo analysis | Create a project key in [OpenAI Platform](https://platform.openai.com/api-keys); see the [API key guide](https://developers.openai.com/api/docs/guides/api-keys) |
| Ollama | `OLLAMA_BASE_URL`, `AI_MODEL`, `AI_VISION_MODEL` | Local alternative to OpenAI; no API key is required | Install Ollama and pull the selected models using the [Ollama quickstart](https://docs.ollama.com/quickstart) |
| Gemini | `GEMINI_API_KEY` | Optional semantic embeddings for recommendation ranking | Create a key in [Google AI Studio](https://aistudio.google.com/api-keys); see the [Gemini API key guide](https://ai.google.dev/gemini-api/docs/api-key) |
| LangSmith | `LANGSMITH_API_KEY`, `LANGSMITH_PROJECT`, `LANGSMITH_ENDPOINT` | Optional LangGraph execution tracing | Create a workspace key using the [LangSmith API key guide](https://docs.langchain.com/langsmith/create-account-api-key) |
| Gmail SMTP | `SMTP_USERNAME`, `SMTP_PASSWORD` | Verification and password-reset email delivery | Enable two-step verification and create a [Google app password](https://support.google.com/accounts/answer/185833?hl=en), or use credentials from another SMTP provider |
| Firebase | `FIREBASE_CREDENTIALS_PATH`, `FIREBASE_PROJECT_ID`, `google-services.json`, `GoogleService-Info.plist` | Push notifications for the backend and mobile apps | Follow [Firebase Admin setup](https://firebase.google.com/docs/admin/setup), [Android setup](https://firebase.google.com/docs/android/setup), and [iOS setup](https://firebase.google.com/docs/ios/setup) |
| Google Maps | `EXPO_PUBLIC_GOOGLE_MAPS_API_KEY`, `EXPO_PUBLIC_GOOGLE_MAPS_WEB_API_KEY` | Native/web maps and reverse geocoding | Create restricted keys using the [Android/iOS Maps guide](https://developers.google.com/maps/documentation/android-sdk/get-api-key) and [Maps JavaScript guide](https://developers.google.com/maps/documentation/javascript/get-api-key) |
| Google Cloud / BigQuery | `GCP_PROJECT_ID`, `GCP_ADC_FILE` | Analytics loading, dbt models, and dashboard queries | Configure Application Default Credentials using the [Google Cloud authentication guide](https://cloud.google.com/docs/authentication/provide-credentials-adc) and follow the [Airflow/BigQuery guide](./docs/analytics/airflow-bigquery-raw.md) |

`JWT_SECRET_KEY` and `AIRFLOW_JWT_SECRET` are generated locally rather than issued by an external provider. Treat them as secrets as well. The backend and frontend example files contain the complete variable list: [backend/.env.example](./backend/.env.example) and [frontend/.env.example](./frontend/.env.example).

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
