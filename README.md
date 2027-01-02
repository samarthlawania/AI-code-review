# Code Review Platform

A manual (human-driven) code review platform. Connect GitHub repositories,
browse pull requests and their diffs, write line comments, record review
findings with a category and severity, and publish comments back to GitHub.

There is deliberately **no AI or machine-learning functionality** in this project.

| Layer | Stack |
| --- | --- |
| Backend | Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2, Psycopg 3, Alembic, HTTPX |
| Frontend | React, TypeScript, Vite, React Router, Axios, Tailwind CSS |
| Database | PostgreSQL 16 |
| Tests | Pytest + FastAPI TestClient, Vitest + React Testing Library |
| Infrastructure | Docker, Docker Compose |

## Quick start (Docker)

```sh
cp .env.example .env          # then set POSTGRES_PASSWORD
docker compose up -d --build
```

| What | URL |
| --- | --- |
| Web app | http://localhost:8080 |
| API | http://localhost:8000/api/v1 |
| Swagger UI | http://localhost:8000/docs |
| PostgreSQL | `localhost:5433` |

Host ports are configurable in `.env` (`FRONTEND_PORT`, `BACKEND_PORT`,
`POSTGRES_HOST_PORT`). PostgreSQL is published on 5433 by default so that it
does not collide with a PostgreSQL already running on the host. The backend
container applies Alembic migrations on start.

Without any GitHub configuration you can already connect **public**
repositories (GitHub allows 60 anonymous API requests per hour): open the web
app, go to *Repositories*, enter e.g. `octocat/Hello-World` and press *Connect*.
Publishing comments and private repositories need GitHub credentials, see
[GitHub App setup](#github-app-setup).

## Local development

### Backend

```sh
docker compose up -d postgres            # database only

cd backend
python3.12 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env                     # then set DATABASE_URL
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload  # http://localhost:8000/docs
```

`DATABASE_URL` example for the Compose database:
`postgresql+psycopg://code_review_user:<password>@localhost:5433/code_review`.

### Frontend

```sh
cd frontend
npm install
npm run dev                              # http://localhost:5173
```

The Vite dev server proxies `/api` to `http://localhost:8000`
(override with `VITE_API_PROXY_TARGET`).

### Tests

```sh
cd backend && .venv/bin/python -m pytest         # needs PostgreSQL running
cd frontend && npm test && npm run typecheck
```

Backend tests never touch the development database. They use the server from
`DATABASE_URL` with `_test` appended to the database name (or
`TEST_DATABASE_URL`), create that database if needed, build the schema **by
running the Alembic migrations**, and wrap every test in a transaction that is
rolled back. GitHub is replaced by an in-memory fake or `httpx.MockTransport`;
tests make no network calls.

### Database migrations

```sh
cd backend
.venv/bin/alembic revision --autogenerate -m "describe change"
.venv/bin/alembic upgrade head
```

A test (`tests/test_models.py`) fails when models and migrations drift apart.

## Configuration

Backend settings come from environment variables (or `backend/.env` for local
development). Secrets are never committed: `.env` files and `*.pem` keys are
git-ignored.

| Variable | Default | Purpose |
| --- | --- | --- |
| `DATABASE_URL` | required | SQLAlchemy URL, `postgresql+psycopg://user:password@host:port/db` |
| `APP_ENV` | `development` | `development`, `production` or `test` |
| `LOG_LEVEL` | `INFO` | Application log level |
| `CORS_ALLOWED_ORIGINS` | `[]` | JSON array of browser origins; only needed if the UI is served from another origin |
| `GITHUB_APP_ID` | – | GitHub App ID |
| `GITHUB_PRIVATE_KEY_PATH` | – | Path to the app's `.pem` private key |
| `GITHUB_PRIVATE_KEY` | – | Alternative: PEM contents (`\n` for line breaks), convenient in Docker |
| `GITHUB_WEBHOOK_SECRET` | – | Secret used to verify webhook signatures; webhooks are refused (503) without it |
| `GITHUB_TOKEN` | – | Optional personal access token used when no app installation applies |
| `GITHUB_API_URL` | `https://api.github.com` | Override for GitHub Enterprise |

## GitHub App setup

1. Create a GitHub App (*Settings → Developer settings → GitHub Apps*).
   - Repository permissions: **Pull requests: Read & write**, **Contents: Read**, **Metadata: Read**.
   - Subscribe to the **Pull request** event.
   - Webhook URL: `https://<your-host>/api/v1/webhooks/github` (use a tunnel such
     as smee.io or ngrok for local development) and choose a webhook secret.
2. Generate a private key and note the App ID.
3. Set `GITHUB_APP_ID`, `GITHUB_PRIVATE_KEY_PATH` (or `GITHUB_PRIVATE_KEY`) and
   `GITHUB_WEBHOOK_SECRET`, then restart the backend.
4. Install the app on the repositories you want to review.
5. Connect the repository in the UI. The installation is discovered
   automatically on *Sync from GitHub* (or enter the installation ID yourself).

How authentication is chosen per request: installation access token (when the
repository has an installation and the app is configured) → `GITHUB_TOKEN` →
anonymous (public read-only).

## API

Full, always up-to-date contracts are in Swagger (`/docs`) and
`/openapi.json`. All routes are under `/api/v1`.

| Area | Endpoints |
| --- | --- |
| Health | `GET /health` |
| Dashboard | `GET /dashboard` |
| Repositories | `POST /repositories`, `GET /repositories`, `GET /repositories/{id}`, `PATCH /repositories/{id}`, `DELETE /repositories/{id}`, `POST /repositories/{id}/sync` |
| Pull requests | `GET /repositories/{id}/pull-requests`, `GET /pull-requests/{id}` (`?refresh=true`), `GET /pull-requests/{id}/files` |
| Reviews | `POST /pull-requests/{id}/reviews`, `GET /reviews`, `GET /reviews/{id}`, `PATCH /reviews/{id}`, `POST /reviews/{id}/comments`, `POST /reviews/{id}/publish` |
| Findings | `POST /reviews/{id}/findings`, `GET /reviews/{id}/findings`, `GET /findings`, `PATCH /findings/{id}`, `DELETE /findings/{id}` |
| Webhooks | `POST /webhooks/github` |

Every error uses one envelope:

```json
{ "error": { "code": "not_found", "message": "Repository 9 was not found.", "details": null } }
```

Codes: `validation_error` (422, with per-field `details`), `bad_request` (400),
`unauthorized` (401), `not_found` (404), `conflict` (409), `github_error` (502),
`github_not_configured` / `webhook_not_configured` (503), `internal_error` (500).

Finding categories: `bug`, `security`, `performance`, `code_quality`.
Severities: `critical`, `high`, `medium`, `low`.
Statuses: `open`, `resolved`, `dismissed`.

## Project structure

```
backend/
  app/
    api/         HTTP layer: routers, dependencies (no business logic)
    core/        settings and the error model / exception handlers
    db/          engine, session factory, declarative base
    models/      SQLAlchemy models and enums
    schemas/     Pydantic request / response models
    services/    business logic (repositories, pull requests, reviews, findings, webhooks)
    github/      GitHub App auth, REST client, diff parser, webhook signatures
  migrations/    Alembic migrations
  tests/
frontend/
  src/
    api/         Axios client, endpoint functions, TypeScript interfaces
    components/  reusable UI (DiffViewer, FindingForm, badges, ...)
    hooks/       data-loading hook
    pages/       one component per screen
docker-compose.yml
```

## Architecture decisions

- **Modular monolith.** One FastAPI process with strict layering:
  routes → services → models. Routes only translate HTTP; services own the
  rules and transactions; the GitHub package knows nothing about the database.
  No queues, workers or microservices are needed for manual reviews.
- **Synchronous SQLAlchemy and HTTPX.** FastAPI runs sync endpoints in a thread
  pool, which is ample for this workload and keeps code and tests simple.
- **GitHub is the source of truth for code; the database stores review data.**
  Repositories and pull request metadata are cached locally (via *sync* and
  webhooks). Changed files and diffs are fetched live and parsed into
  hunks/lines with old and new line numbers. Repository code is never cloned
  or executed.
- **A review is pinned to a commit.** A review session stores the pull
  request's head SHA when it starts; comments are published against that
  commit, and the UI warns when the pull request has moved on.
- **Publishing is explicit and retryable.** Comments are drafts until
  `POST /reviews/{id}/publish` sends all unpublished ones as a single GitHub
  review. Local state changes only after GitHub accepts it.
- **Webhooks are verified, then deduplicated atomically.** The HMAC-SHA256
  signature is checked against the raw body in constant time before the
  payload is parsed. The delivery ID is inserted with
  `INSERT ... ON CONFLICT DO NOTHING` on a unique column, so redeliveries
  (even concurrent ones) are processed once. Failed deliveries may be retried.
- **Enumerations are strings with CHECK constraints** rather than PostgreSQL
  enum types: the database still rejects invalid values, and adding a value is
  a trivial migration.
- **One error envelope** for domain, validation, HTTP and unexpected errors,
  so clients handle failures uniformly.
- **Same-origin frontend.** Nginx (Docker) and Vite (development) proxy `/api`
  to the backend, so no CORS configuration is required by default.
- **No user accounts in this MVP.** The reviewer is a free-text name and the
  API is unauthenticated; run it on a trusted network only.

## Known limitations

- No authentication / multi-tenancy (intentional for the local MVP).
- Pull request sync imports the 300 most recently updated pull requests.
- List endpoints page with `limit` / `offset` (max 200) and return no totals.
- Findings are tracked in the platform only; comments are what is published to GitHub.
