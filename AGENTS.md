# Project notes for agents

Manual code review platform (no AI features — do not add any).

## Commands

- Database for dev/tests: `docker compose up -d postgres` (host port 5433)
- Backend tests: `cd backend && .venv/bin/python -m pytest`
  (uses `<DATABASE_URL database>_test`, schema built from Alembic migrations)
- Backend dev server: `cd backend && .venv/bin/uvicorn app.main:app --reload`
- New migration: `cd backend && .venv/bin/alembic revision --autogenerate -m "..."`
- Frontend tests / types / build: `cd frontend && npm test && npm run typecheck && npm run build`
- Full stack: `docker compose up -d --build` (UI :8080, API :8000)

## Conventions

- Backend layering: `api/routes` (HTTP only) → `services` (logic, commits) → `models`.
  GitHub access only through `app/github/client.py` (inject via `app.api.deps.GitHub`).
- Raise `app.core.errors.AppError` subclasses; never return ad-hoc error bodies.
- Request schemas extend `RequestModel` (unknown fields rejected).
- Every schema change needs an Alembic migration; `tests/test_models.py` checks for drift.
- Tests must not call the network: use `tests/fakes.py` or `httpx.MockTransport`.
- Never print or commit `.env` contents.
