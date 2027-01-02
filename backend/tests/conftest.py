"""Test harness.

Tests run against a dedicated PostgreSQL database (never the development
one). The schema is built once per session by running the Alembic migrations,
and every test runs inside a transaction that is rolled back afterwards.
"""

import os
from collections.abc import Iterator
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL, make_url

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _resolve_test_database_url() -> URL:
    explicit = os.environ.get("TEST_DATABASE_URL")
    if explicit:
        return make_url(explicit)
    base = os.environ.get("DATABASE_URL")
    if not base:
        from dotenv import dotenv_values

        base = dotenv_values(BACKEND_DIR / ".env").get("DATABASE_URL")
    if not base:
        raise RuntimeError("Set TEST_DATABASE_URL or DATABASE_URL to run the tests.")
    url = make_url(base)
    database = url.database or ""
    return url if database.endswith("_test") else url.set(database=f"{database}_test")


TEST_DATABASE_URL = _resolve_test_database_url()
if not (TEST_DATABASE_URL.database or "").endswith("_test"):
    raise RuntimeError("Refusing to run tests: database name must end with '_test'.")

os.environ["DATABASE_URL"] = TEST_DATABASE_URL.render_as_string(hide_password=False)
os.environ["APP_ENV"] = "test"
os.environ["GITHUB_WEBHOOK_SECRET"] = "test-webhook-secret"
for _name in (
    "GITHUB_APP_ID",
    "GITHUB_PRIVATE_KEY",
    "GITHUB_PRIVATE_KEY_PATH",
    "GITHUB_TOKEN",
):
    os.environ[_name] = ""

import pytest  # noqa: E402
from alembic import command  # noqa: E402
from alembic.config import Config  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.db.session import engine, get_db  # noqa: E402
from app.github.client import get_github_client  # noqa: E402
from app.main import app  # noqa: E402
from tests.fakes import FakeGitHubClient  # noqa: E402


def _ensure_test_database_exists() -> None:
    admin_engine = create_engine(
        TEST_DATABASE_URL.set(database="postgres"), isolation_level="AUTOCOMMIT"
    )
    try:
        with admin_engine.connect() as connection:
            exists = connection.execute(
                text("SELECT 1 FROM pg_database WHERE datname = :name"),
                {"name": TEST_DATABASE_URL.database},
            ).scalar()
            if not exists:
                connection.execute(
                    text(f'CREATE DATABASE "{TEST_DATABASE_URL.database}"')
                )
    finally:
        admin_engine.dispose()


@pytest.fixture(scope="session", autouse=True)
def database_schema() -> Iterator[None]:
    _ensure_test_database_exists()
    with engine.begin() as connection:
        connection.execute(text("DROP SCHEMA public CASCADE"))
        connection.execute(text("CREATE SCHEMA public"))
    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")
    yield
    engine.dispose()


@pytest.fixture
def db_session() -> Iterator[Session]:
    connection = engine.connect()
    transaction = connection.begin()
    session = Session(
        bind=connection,
        autoflush=False,
        expire_on_commit=False,
        join_transaction_mode="create_savepoint",
    )
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture
def github() -> FakeGitHubClient:
    return FakeGitHubClient()


@pytest.fixture
def client(db_session: Session, github: FakeGitHubClient) -> Iterator[TestClient]:
    def per_request_session() -> Iterator[Session]:
        # Production opens a fresh session per request; forget loaded objects
        # after each request so no test passes thanks to stale identity-map state.
        try:
            yield db_session
        finally:
            db_session.expunge_all()

    app.dependency_overrides[get_db] = per_request_session
    app.dependency_overrides[get_github_client] = lambda: github
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
