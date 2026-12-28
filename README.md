# AI-code-review

## Backend configuration

Start with [`backend/.env.example`](./backend/.env.example) as `backend/.env`.
Environment variables override the file. Restart the API and worker after changes.

| Variable | Default | Purpose |
| --- | --- | --- |
| `APP_NAME` | `AI Code Review API` | API title and root message |
| `APP_ENV` | `development` | `development` or `production` |
| `API_VERSION` | `v1` | API metadata and route prefix, e.g. `/api/v1` |
| `LOG_LEVEL` | `INFO` | Application logs: `DEBUG`, `INFO`, `WARNING`, `ERROR`, `CRITICAL` |
| `DATABASE_URL` | Required | SQLAlchemy URL, e.g. `postgresql+psycopg://user:password@localhost:5432/review` |
| `REDIS_URL` | Local Redis | Shared Celery URL; if unset, broker uses local DB 0 and results use DB 1 |
| `LLM_PROVIDER` | `openai` | `openai`, `gemini` or `ollama` (selection only; reviews are simulated) |
| `CORS_ALLOWED_ORIGINS` | `[]` | JSON array of exact browser origins, e.g. `["http://localhost:5173"]` |

## Backend review jobs

Review jobs are stored in PostgreSQL and dispatched to a Celery worker using
Redis. Set `CELERY_BROKER_URL` or `CELERY_RESULT_BACKEND` to override
`REDIS_URL` for either service.

Start Redis with Docker Compose:

```sh
docker compose -f infrastructure/docker-compose.yml up -d redis
```

Apply migrations and start the API and worker in separate terminals:

```sh
cd backend
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload
```

```sh
cd backend
.venv/bin/celery -A app.core.celery_app:celery_app worker --loglevel=info
```

Submit a review with `POST /api/v1/reviews` and JSON containing
`repository_id` and `pull_request_number`. The response contains the queued
job; retrieve its current status from `GET /api/v1/reviews/{id}` or list jobs
with `GET /api/v1/reviews`.