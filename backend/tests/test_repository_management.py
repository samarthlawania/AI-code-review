import os
from collections.abc import Generator, Iterator

os.environ["DATABASE_URL"] = "postgresql+psycopg://test:test@localhost/test"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture
def client() -> Iterator[TestClient]:
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    testing_session_local = sessionmaker(
        bind=engine,
        autoflush=False,
        expire_on_commit=False,
    )
    Base.metadata.create_all(bind=engine)

    def override_get_db() -> Generator[Session, None, None]:
        with testing_session_local() as db:
            yield db

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    app.dependency_overrides.update(original_overrides)
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


def test_repository_crud(client):
    payload = {
        "github_repo_id": 123,
        "name": "AI Code Review",
        "full_name": "samarthlawania/AI-code-review",
        "html_url": "https://github.com/samarthlawania/AI-code-review",
        "default_branch": "main",
    }

    created = client.post("/api/v1/repositories", json=payload)
    assert created.status_code == 201
    repository = created.json()
    assert repository["id"] == 1
    assert repository["full_name"] == payload["full_name"]

    listed = client.get("/api/v1/repositories")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [1]

    fetched = client.get("/api/v1/repositories/1")
    assert fetched.status_code == 200
    assert fetched.json()["html_url"] == payload["html_url"]

    updated_payload = {
        **payload,
        "name": "Updated Repository",
        "default_branch": "develop",
    }
    updated = client.put("/api/v1/repositories/1", json=updated_payload)
    assert updated.status_code == 200
    assert updated.json()["name"] == "Updated Repository"
    assert updated.json()["default_branch"] == "develop"

    deleted = client.delete("/api/v1/repositories/1")
    assert deleted.status_code == 204
    assert deleted.content == b""
    assert client.get("/api/v1/repositories/1").status_code == 404


def test_duplicate_repository_returns_conflict(client):
    payload = {
        "name": "Repository",
        "full_name": "owner/repo",
        "html_url": "https://github.com/owner/repo",
    }
    assert client.post("/api/v1/repositories", json=payload).status_code == 201

    duplicate = client.post("/api/v1/repositories", json=payload)
    assert duplicate.status_code == 409
